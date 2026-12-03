#include <iostream>
#include <cmath>

double temperature(double cels, char how) {

    double f, k, result;
    std::cout << "How many degrees celsius?\n";
    std::cin >> cels;
    std::cout << "To which degrees you want to convert? (f, k)\n";
    std::cin >> how;

    if (how == 'f') {
        result = (cels * 9 / 5) + 32;
    }
    else if (how == 'k') {
        result = cels + 273.15;
    }
    else {
        std::cout << "This is not a valid format.\n";
    }

    return result;
}

int main() {

    std::cout << "The result is: " << temperature << "\n";
}