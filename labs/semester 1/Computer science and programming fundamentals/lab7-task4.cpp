#include <iostream>
#include <cmath>
#include <cstdlib>
#include <ctime>

double fun1(double x, int & code) {
    double res = 1;
    int count = 0;
    res = std::log(cos(pow(x,2)));
    if(cos(pow(x, 2)) > 0) {
        code = 1;
    }
    else {
        code = -1;
    }
    return code;

}

void generate(double tab[], int& N) {
    for(int i = 0; i < N; i++) {
    tab[i] = -5+15.0*rand()/RAND_MAX;
    }
    
}

void fill(double tabX[], double tabY[], int tabK[]){

tabY[i] = fun1(tabX[i], tabK[i]);




}


