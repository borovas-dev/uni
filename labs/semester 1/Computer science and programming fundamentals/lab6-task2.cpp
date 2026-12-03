#include <iostream>
#include <cmath>

double potega(double x, int n) {

double result;
result = pow(x, n);

return result;
}

int main() {
    double x;
    int n;
    std::cout << "Enter x:\n";
    std::cin >> x;
    std::cout << "Enter n\n";
    std::cin >> n;
std::cout << "The result is: " << potega(x, n);

}