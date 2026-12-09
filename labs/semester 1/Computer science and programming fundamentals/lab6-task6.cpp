#include <iostream>
#include <cstdlib>
#include <ctime>

using namespace std;

void fill(int tab[], int N)
{
    for (int i = 0; i < N; i++)
    {
        tab[i] = rand() % 11 - 5;
    }
}

void display(int tab[], int N)
{
    for (int i = 0; i < N; i++)
    {
        cout << tab[i] << " ";
    }
    cout << endl;
}

int main()
{
    srand(time(NULL));
    const int N = 10;
    int tab[N];

    fill(tab, N);
    display(tab, N);

    return 0;
}