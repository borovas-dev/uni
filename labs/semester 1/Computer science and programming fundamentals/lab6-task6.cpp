#include <iostream>
#include <cstdlib>
#include <ctime>

void fill(int tab[], int& N) {
    srand(time(NULL));
    for(int i=0; i < N; i++) {
        tab[i] =  rand() % 11 - 5;
    }
}
void display(int tab[], int& N) {
    fill(0, N);
    for(int i=0; i < N; i++) {
        std::cout << tab[i] << " \n";
    }
}

int main() {
    int N;
    std::cout << "how many numbers do you want in the array?\n";
    std::cin >> N;
    display(0, N);
}