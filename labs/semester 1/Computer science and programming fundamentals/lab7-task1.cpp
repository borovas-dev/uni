#include <iostream>
#include <cstdlib>
#include <ctime>
#include <iomanip>

void generate(double tab[], int& N) {
    for(int i = 0; i < N; i++) {
    tab[i] = -5+15.0*rand()/RAND_MAX;
    }
    
}

void present(double tab[], int& N) {
    generate(tab, N);
    for(int i = 0; i < N; i++) {
    std::cout << std::setw(10) << tab[i] << "\n";
}
}

int main() {
    srand(time(NULL));
    int N;
    double tab[100];
    std::cout << "Declare how many numbers (N):\n";
    std::cin >> N;
    present(tab, N);
}