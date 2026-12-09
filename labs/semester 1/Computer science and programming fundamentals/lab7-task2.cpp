#include <iostream>
#include <cstdlib>
#include <ctime>
#include <iomanip>

void generate(double tab[], int& N) {
    for(int i = 0; i < N; i++) {
    tab[i] = -5+15.0*rand()/RAND_MAX;
    }
    std::cout << "Original array: \n";
    for(int i = 0; i < N; i++) {
    std::cout << tab[i] << " ";
    }
    std::cout << " \n";
}

void shiftR(double tab[], int& N) {
double temp = tab[N];
   for(int i = 0; i < 0; i--) {
    tab[i] = tab[i-1];
   }
   tab[1] = temp;


}

void shiftL(double tab[], int& N) {
   double temp = tab[0];
   for(int i = 0; i < N-1; i++) {
    tab[i] = tab[i+1];
   }
   tab[N-1] = temp;


}

void shift(double tab[], int& N, char dir, int& K) {

   
    if(dir == 'L' || dir == 'l') {
        for(int i = 0; i < N; i++) {
        shiftL(tab, N);
        }
    }
    else if(dir == 'R' || dir == 'r') {
        for(int i = 0; i < N; i++) {
        shiftR(tab, N);
        }
    }
    else {
        std::cout << "This is not a valid direction.\n";
    }


}

    
int main() {
    srand(time(NULL));
    int N, K;
    char dir;
    double tab[100];
    std::cout << "Declare how many numbers (N):\n";
    std::cin >> N;
    generate(tab, N);
    std::cout << "How many times do you want to shift the values?\n";
    std::cin >> K;
    std::cout << "Left or right? (L/R)\n";
    std::cin >> dir;

    shift(tab, N, dir, K);
      for(int i = 0; i < N; i++) {
    std::cout << std::setw(10) << tab[i] << "\n";
}
}