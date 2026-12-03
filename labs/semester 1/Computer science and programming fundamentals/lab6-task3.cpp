#include <iostream>
#include <cmath>

double suma_sin(int a, int b, double x) {
    double sum = 0, angle, sinus;
    double e = exp(1);
    for (int i = a; i <= b; i++) {
        angle = i + pow(e, x);
       sinus = std::sin(angle);
       sum = sum + angle;
    }
}

int main() {
    double a, b, x;
    std::cout << "Enter a:\n";
    std::cin >> x;
    std::cout << "Enter b:\n";
    std::cin >> b;
    std::cout << "Enter x:\n";
    std::cin >> x;

    std::cout << "The result is: " << suma_sin(a, b, x) << "\n";
}