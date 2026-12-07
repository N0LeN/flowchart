"""Qt desktop with editable scene, source navigation, recovery and export."""
import json
import os
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QRectF, Signal, QStandardPaths
from PySide6.QtGui import QAction, QColor, QBrush, QPen, QPainter, QPolygonF, QFont, QSyntaxHighlighter, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QSplitter, QPlainTextEdit,
    QGraphicsView, QGraphicsScene, QGraphicsPolygonItem, QGraphicsEllipseItem,
    QGraphicsLineItem, QGraphicsTextItem, QDockWidget, QTreeWidget, QTreeWidgetItem,
    QFileDialog, QMessageBox, QComboBox, QToolBar, QLabel, QInputDialog, QGraphicsItemGroup, QGraphicsItem, QGraphicsPathItem)
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainterPath
from .core import analyze_source
from .export import export_scene
from .storage import save, load, recovery_path, save_snapshot
from . import legacy

class CanvasItem(QGraphicsItemGroup):
    def __init__(self, polygon, index, window):
        super().__init__()
        self.polygon_item = QGraphicsPolygonItem(polygon)
        self.polygon_item.setBrush(QBrush(QColor("white")))
        self.polygon_item.setPen(QPen(QColor("#202733"), 1.5))
        self.addToGroup(self.polygon_item)
        self.index, self.window = index, window
        self.setZValue(2)
        self.setFlags(self.GraphicsItemFlag.ItemIsMovable | self.GraphicsItemFlag.ItemIsSelectable |
                      self.GraphicsItemFlag.ItemSendsGeometryChanges)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.window.selected_shape(self.index)
    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.window.record_move(self.index, self.pos())
        self.window.update_connectors()

class DiagramView(QGraphicsView):
    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(self.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
    def wheelEvent(self, event):
        self.scale(1.15 if event.angleDelta().y() > 0 else 1/1.15,
                   1.15 if event.angleDelta().y() > 0 else 1/1.15)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Flowchart Studio 2.0')
        self.resize(1400, 850)
        self.path = None
        self.source_path = None
        self.overrides = {}
        self.node_labels = {}
        self._last_source = ""
        self.scene_model = None
        self.mapping = []
        self.shape_items = []
        self.connectors = []
        self._shape_lookup = {}
        self.dirty = False
        self.undo_stack = []
        self.redo_stack = []
        self._loading = False
        self.editor = QPlainTextEdit()
        self.editor.setFont(QFont('Consolas', 11))
        self.editor.setPlaceholderText('Введите Python, C# или C++ код...')
        self.editor.textChanged.connect(self.on_edit)
        self.editor.cursorPositionChanged.connect(self.sync_cursor)
        self.graphics = QGraphicsScene(self)
        self.view = DiagramView(self.graphics)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self.editor); split.addWidget(self.view)
        split.setSizes([580, 820]); self.setCentralWidget(split)
        self.tree = QTreeWidget(); self.tree.setHeaderLabels(['Узел / строка'])
        self.tree.itemClicked.connect(self.jump_from_tree)
        dock = QDockWidget('Структура алгоритма', self)
        dock.setWidget(self.tree); self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
        self.language = QComboBox()
        self.language.addItems(['auto','python','csharp','cpp'])
        self.language.currentTextChanged.connect(lambda _: self.schedule_build())
        self.status = QLabel('Готово')
        self.statusBar().addPermanentWidget(self.status)
        toolbar = QToolBar('Основные действия'); self.addToolBar(toolbar)
        self.action(toolbar, 'Открыть', self.open_file, 'Ctrl+O')
        self.action(toolbar, 'Сохранить', self.save_file, 'Ctrl+S')
        self.action(toolbar, 'Схема', self.build, 'F5')
        self.action(toolbar, 'Экспорт', self.export, 'Ctrl+E')
        self.action(toolbar, 'Отменить сдвиг', self.undo_move, 'Ctrl+Z')
        self.action(toolbar, 'Повторить сдвиг', self.redo_move, 'Ctrl+Shift+Z')
        self.action(toolbar, 'Подогнать', self.fit_scene, 'Ctrl+0')
        self.action(toolbar, 'Сбросить расположение', self.reset_layout, 'Ctrl+R')
        self.action(toolbar, 'Найти', self.find_text, 'Ctrl+F')
        self.action(toolbar, 'Сохранить как', self.save_as, 'Ctrl+Shift+S')
        toolbar.addWidget(QLabel(' Язык: ')); toolbar.addWidget(self.language)
        self.debounce = QTimer(self); self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.build)
        self.autosave = QTimer(self); self.autosave.setInterval(30000)
        self.autosave.timeout.connect(self.save_recovery); self.autosave.start()
        self.editor.setPlainText('def main():\n    total = 0\n    for i in range(5):\n        total += i\n    print(total)\n')
        self.build()
    def action(self, toolbar, name, callback, shortcut):
        a = QAction(name, self); a.setShortcut(shortcut); a.triggered.connect(callback)
        toolbar.addAction(a); self.addAction(a)
    def on_edit(self):
        if not self._loading:
            self.dirty = True; self.schedule_build()
    def schedule_build(self):
        self.debounce.start(450)
    def build(self):
        code = self.editor.toPlainText()
        if not code.strip():
            self.graphics.clear(); self.tree.clear(); return
        try:
            _, scene, mapping = analyze_source(code, self.language.currentText())
        except Exception as e:
            self.status.setText('Ошибка анализа: ' + str(e)[:150]); return
        self.scene_model, self.mapping = scene, mapping
        self.graphics.clear(); self.tree.clear(); self.shape_items = []; self.connectors = []; self._shape_lookup = {}
        polygons = []
        labels = []
        for index, primitive in enumerate(scene.items):
            kind = primitive[0]
            if kind == 'poly':
                item = CanvasItem(QPolygonF([QPointF(*p) for p in primitive[1]]), index, self)
                self.graphics.addItem(item)
                polygons.append((index, item, primitive[1]))
                offset = self.overrides.get(str(index), [0, 0])
                item.setPos(*offset); self.shape_items.append(item); self._shape_lookup[index] = item
            elif kind == 'line':
                pts = primitive[1]
                for a,b in zip(pts, pts[1:]):
                    obj = self.graphics.addLine(*a, *b, QPen(QColor('#263446'), primitive[3]))
                    obj.setZValue(-2)
                    self.connectors.append((obj, tuple(a), tuple(b)))
            elif kind == 'circle':
                _, x,y,r,_,_ = primitive
                self.graphics.addEllipse(x-r,y-r,2*r,2*r)
            elif kind == 'text':
                obj = QGraphicsTextItem(primitive[3]); obj.setDefaultTextColor(QColor('#182333'))
                bounds = obj.boundingRect(); obj.setPos(primitive[1]-bounds.width()/2,primitive[2]-bounds.height()/2)
                self.graphics.addItem(obj)
                labels.append((primitive[1], primitive[2], obj))
        # Associate text with the smallest enclosing shape. Moving a shape then
        # moves its label too; labels no longer drift independently.
        for x, y, label in labels:
            matches = []
            for idx, group, points in polygons:
                if group.polygon_item.polygon().containsPoint(QPointF(x,y), Qt.FillRule.OddEvenFill):
                    matches.append((group.polygon_item.boundingRect().width()*group.polygon_item.boundingRect().height(), group))
            if matches:
                group = min(matches, key=lambda pair: pair[0])[1]
                label.setParentItem(group)
                label.setPos(label.pos()-group.pos())
        for node in mapping:
            it = QTreeWidgetItem([f'{node.line}: {node.kind} — {node.label[:55]}'])
            it.setData(0, Qt.ItemDataRole.UserRole, node.line); self.tree.addTopLevelItem(it)
        self.update_connectors()
        self.graphics.setSceneRect(self.graphics.itemsBoundingRect().adjusted(-20,-20,20,20))
        self._last_source = code
        self.status.setText(f'{len(mapping)} связанных элементов · {len(self.shape_items)} фигур')
    def update_connectors(self):
        """Reattach line endpoints to moved shapes while retaining intermediate segments."""
        if not self.shape_items: return
        shapes = [(item, item.polygon_item.polygon().boundingRect()) for item in self.shape_items]
        def anchor(xy):
            pt = QPointF(*xy)
            for item, rect in shapes:
                if rect.adjusted(-3,-3,3,3).contains(pt):
                    return item
            return None
        for line, a, b in self.connectors:
            start, end = QPointF(*a), QPointF(*b)
            src, dst = anchor(a), anchor(b)
            if src: start += src.pos()
            if dst: end += dst.pos()
            line.setLine(start.x(), start.y(), end.x(), end.y())

    def fit_scene(self):
        self.view.fitInView(self.graphics.itemsBoundingRect().adjusted(-20,-20,20,20), Qt.AspectRatioMode.KeepAspectRatio)

    def reset_layout(self):
        if not self.overrides: return
        previous = dict(self.overrides)
        for key, value in previous.items():
            self._apply_move(int(key), [0,0])
        self.undo_stack.append(('layout', previous, {}))
        self.redo_stack.clear()

    def find_text(self):
        query, ok = QInputDialog.getText(self, 'Поиск', 'Найти в коде:')
        if ok and query:
            if not self.editor.find(query):
                self.editor.moveCursor(QTextCursor.MoveOperation.Start)
                self.editor.find(query)

    def selected_shape(self, index):
        if not self.mapping: return
        shape_number = sum(1 for x in self.scene_model.items[:index] if x[0]=='poly')
        line = self.mapping[min(shape_number, len(self.mapping)-1)].line
        self.go_line(line)
    def record_move(self, index, pos):
        old = self.overrides.get(str(index), [0,0]); new = [round(pos.x(),2),round(pos.y(),2)]
        if old != new:
            self.undo_stack.append((index, old, new)); self.redo_stack.clear()
            self.overrides[str(index)] = new; self.dirty = True
    def _apply_move(self, index, pos):
        self.overrides[str(index)] = pos
        for item in self.shape_items:
            if item.index == index: item.setPos(*pos)
        self.update_connectors()
        self.dirty = True
    def undo_move(self):
        if self.undo_stack:
            item = self.undo_stack.pop(); self.redo_stack.append(item)
            if item[0] == 'layout':
                for key, value in item[1].items(): self._apply_move(int(key), value)
            else: self._apply_move(item[0], item[1])
    def redo_move(self):
        if self.redo_stack:
            item = self.redo_stack.pop(); self.undo_stack.append(item)
            if item[0] == 'layout':
                for key in item[1]: self._apply_move(int(key), [0,0])
            else: self._apply_move(item[0], item[2])
    def go_line(self, line):
        block = self.editor.document().findBlockByLineNumber(max(0,line-1))
        if block.isValid():
            cursor = QTextCursor(block); self.editor.setTextCursor(cursor)
            self.editor.centerCursor()
    def jump_from_tree(self, item):
        self.go_line(item.data(0, Qt.ItemDataRole.UserRole))
    def sync_cursor(self):
        line = self.editor.textCursor().blockNumber()+1
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            if it.data(0, Qt.ItemDataRole.UserRole) == line:
                self.tree.setCurrentItem(it); break
    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Открыть', '', 'Проекты (*.fcs *.json);;Исходный код (*.py *.cs *.cpp *.c *.h);;Все файлы (*)')
        if not path: return
        try:
            if Path(path).suffix.lower() in ('.fcs', '.json'):
                data = load(path); code = data['code']; language = data.get('language','auto')
                overrides = data.get('overrides',{}); self.source_path = None
            else:
                code = legacy.read_text_file(path)
                language = {'.py':'python','.cs':'csharp','.cpp':'cpp','.c':'cpp','.h':'cpp'}.get(Path(path).suffix.lower(),'auto')
                overrides = {}; self.source_path = path
            self.path = path if path.endswith(('.fcs','.json')) else None
            self._loading=True; self.editor.setPlainText(code)
            self.language.setCurrentText(language); self.overrides=overrides
            self._loading=False; self.dirty=False
            if self.path and Path(recovery_path(self.path)).exists():
                rec = Path(recovery_path(self.path))
                if rec.stat().st_mtime > Path(self.path).stat().st_mtime:
                    if QMessageBox.question(self,'Восстановление','Найдена более новая резервная копия. Восстановить?') == QMessageBox.StandardButton.Yes:
                        data = load(rec); self.editor.setPlainText(data['code']); self.overrides=data.get('overrides',{})
                        self.dirty=True
            self.build(); self.setWindowTitle('Flowchart Studio 2.0 — '+Path(path).name)
        except Exception as e:
            self._loading=False; QMessageBox.critical(self,'Ошибка открытия',str(e))
    def save_as(self):
        old = self.path
        self.path = None
        self.save_file()
        if self.path is None: self.path = old

    def save_file(self):
        path = self.path
        if not path:
            path, _ = QFileDialog.getSaveFileName(self,'Сохранить проект','','Flowchart Studio (*.fcs)')
            if not path: return
            if not path.lower().endswith('.fcs'): path += '.fcs'
        try:
            save(path,self.editor.toPlainText(),self.language.currentText(),self.overrides)
            self.path=path; self.dirty=False; self.status.setText('Проект сохранён')
        except Exception as e: QMessageBox.critical(self,'Ошибка сохранения',str(e))
    def save_recovery(self):
        if not self.dirty: return
        path = recovery_path(self.path) if self.path else str(Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))/'unsaved.fcs')
        try: save_snapshot(path,self.editor.toPlainText(),self.language.currentText(),self.overrides)
        except Exception as e: self.status.setText('Автосохранение: '+str(e)[:100])
    def export(self):
        if self.scene_model is None: return
        path,_ = QFileDialog.getSaveFileName(self,'Экспорт схемы','','PDF (*.pdf);;SVG (*.svg);;PNG (*.png)')
        if not path: return
        try:
            # Export the rendered Qt scene so labels move together with blocks.
            # PDF and SVG preserve vector geometry through QPainter.
            from .qt_export import export_graphics_scene
            export_graphics_scene(self.graphics, path)
            self.status.setText('Экспорт: '+path)

        except Exception as e: QMessageBox.critical(self,'Ошибка экспорта',str(e))
    def closeEvent(self,event):
        if self.dirty:
            result=QMessageBox.question(self,'Несохранённые изменения','Сохранить изменения перед выходом?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
            if result==QMessageBox.StandardButton.Cancel: event.ignore(); return
            if result==QMessageBox.StandardButton.Yes:
                self.save_file()
                if self.dirty: event.ignore(); return
            else: self.save_recovery()
        event.accept()

def launch():
    app=QApplication.instance() or QApplication([])
    window=MainWindow(); window.show()
    return app.exec()
