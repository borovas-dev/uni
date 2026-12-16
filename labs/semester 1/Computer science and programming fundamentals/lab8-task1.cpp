#include <iostream>
#include <cmath>

double f1(double x, int n) {
    double result = 0;
    for(int i=1; i <= n; i++) {
        result = result + 1/(pow(x, i));
    }
    std::cout << result << "\n";
    return result;
}

int main() {
    double x;
    int n;

  std::cout << "enter x:\n";
  std::cin >> x;
  std::cout << "enter n:\n";
  std::cin >> n;
while(x != 0 && n > 0) {
f1(x, n);
std::cout << "enter x:\n";
std::cin >> x;
std::cout << "enter n:\n";
std::cin >> n;
}
}