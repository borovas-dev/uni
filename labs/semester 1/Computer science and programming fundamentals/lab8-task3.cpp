#include <iostream>
#include <cmath>

int N;

void sort(int tab[], int how) {
    int temp;
    for (int i = 0; i < N - 1; i++) {
        for (int a = 0; a < N - 1 - i; a++) {
            bool swap = 0;
            if (how == 1 && tab[a] > tab[a+1]) {
                swap = 1;
            }
            if (how == -1 && tab[a] < tab[a+1]) { 
                swap = 1;
            }
            if (swap == 1) {
                temp = tab[a];
                tab[a] = tab[a+1];
                tab[a+1] = temp;
            }
        }
    }
}

int main() {
    int how;
    std::cout << "how many numbers to enter?\n";
    std::cin >> N;
    int tab[N];
    for(int i=0; i < N; i++) {
        std::cout << "enter number for tab[" << i << "]\n";
        std::cin >> tab[i];
    }
    std::cout << "sort increasing or decreasing? 1 for increasing, -1 for decreasing\n";
    std::cin >> how;
    sort(tab, how);
    for (int i = 0; i < N; i++) {
        std::cout << tab[i] << " ";
}
}