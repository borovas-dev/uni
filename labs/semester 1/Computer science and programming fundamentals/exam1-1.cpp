#include <iostream>
#include <cstdlib>
#include <ctime>
#include <cmath>

int main() {

std::srand(std::time(NULL));

int K = 0, range = 0;
double devi = 0;
double mean = 0;
double devisum = 0;
double sum = 0;
int N = 0;

std::cout << "How many array elements? (Input 1000000 to exit)\n";
std::cin >> N;

if(N == 1000000) {
    return 1;
}
else if(N == 0) {
    std::cout << "That is NOT a valid number!\n";
    return 1;
}


std::cout << "What is the threshold value?\n";
std::cin >> K;
int array[N];



for(int i = 0; i < N; i++) {
    array[i] = rand() % 21 - 10;
    sum = sum + array[i];
}

mean = sum / N;

for(int i=0; i < N; i++) {
    devisum = devisum + std::pow(array[i] - mean, 2);

}
devi = std::sqrt(devisum / N);
double msd = mean - devi;
double psd = mean + devi;


for(int i = 0; i < N; i++) {

    if(array[i] < psd && array[i] > msd) {
        range++;
    }
}

std::cout << "The mean is: " << mean << "\n";
std::cout << "The standard deviation is: " << devi << "\n";
std::cout << "There are " << range << " numbers between " << msd << "and " << psd << "\n";



}
