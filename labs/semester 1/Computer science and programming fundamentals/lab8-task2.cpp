#include <iostream>
#include <cmath>

double f2(double x, int & code) {
    double func;
    func = (1/3)*x*std::log(x) + (1/3)*x*std::atan(x) + (1/3)*x*std::exp(x);
        if(code == -1) {
            std::cout << "not in domain\n";
        }
        else {
            std::cout << "f(x) = " << func << "\n";
        }
        return func;
    }

    int main() {
        double x;
        int code;
        std::cout << "podaj x:\n";
        std::cin >> x;
        if(x<0) {
            code = -1;
        }
        else {
            code = 1;
        }
    f2(x, code);

    }

