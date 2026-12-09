#include <iostream>
#include <cmath>

double fun1(double x, int & code) {
    double res = 1;
    int count = 0;
    res = std::log(cos(pow(x,2)));
    if(cos(pow(x, 2)) > 0) {
        code = 1;
    }
    else {
        code = -1;
        count++;
    }

    if(count == 3) {
    return code;
    }

}

int main() {
    int code;
    double res, x;
    fun1(x, code); 
    return 0;
    }