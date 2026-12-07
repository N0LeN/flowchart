using System;
class Program {
    static void Main() {
        int value = int.Parse(Console.ReadLine());
        if (value > 0) {
            Console.WriteLine("positive");
        } else {
            Console.WriteLine("zero or negative");
        }
    }
}
