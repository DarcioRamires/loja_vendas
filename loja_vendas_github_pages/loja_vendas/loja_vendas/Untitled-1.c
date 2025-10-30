/*
  SimpleLocalPanel - versão em C
  Desenvolvedor: Darcio Ramires de Lima
  Licença: MIT (livre)

  Este programa é um painel simples que permite:
  - cadastrar/listar/remover livros
  - cadastrar/listar/remover usuários (admin/aluno)
  - salvar e carregar os dados localmente em CSV (books.csv, users.csv)
  - não há qualquer conectividade com a internet

  Como compilar:
  Linux/macOS:
    gcc -o simple_panel main.c
  Windows (MinGW):
    gcc -o simple_panel.exe main.c

  Observações:
  - Arquivos CSV serão criados na mesma pasta do executável.
  - Formato dos CSVs: id;campo1;campo2;...
*/

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

#define MAX_LINE 1024
#define BOOKS_FILE "books.csv"
#define USERS_FILE "users.csv"

typedef struct {
    int id;
    char title[256];
    char author[256];
    char category[128];
    char notes[256];
} Book;

typedef struct {
    int id;
    char name[256];
    char role[64]; /* "admin" ou "aluno" */
    char email[256];
} User;

/* --- Utility functions --- */
static void trim_newline(char *s) {
    size_t l = strlen(s);
    if (l==0) return;
    if (s[l-1]=='\n') s[l-1]=0;
    if (l>1 && s[l-2]=='\r') s[l-2]=0;
}

static void read_input(const char *prompt, char *out, size_t size) {
    printf("%s", prompt);
    if (fgets(out, (int)size, stdin)==NULL) {
        out[0]='\0';
        return;
    }
    trim_newline(out);
}

/* --- CSV helpers --- */
static int next_id_from_file(const char *filename) {
    FILE *f = fopen(filename, "r");
    int maxid = 0;
    if (!f) return 1;
    char buf[MAX_LINE];
    while (fgets(buf, sizeof(buf), f)) {
        int id = 0;
        if (sscanf(buf, "%d;", &id)==1) {
            if (id > maxid) maxid = id;
        }
    }
    fclose(f);
    return maxid + 1;
}

/* --- Book operations --- */
static void add_book() {
    Book b;
    b.id = next_id_from_file(BOOKS_FILE);
    read_input("Título: ", b.title, sizeof(b.title));
    read_input("Autor: ", b.author, sizeof(b.author));
    read_input("Categoria: ", b.category, sizeof(b.category));
    read_input("Observações: ", b.notes, sizeof(b.notes));

    FILE *f = fopen(BOOKS_FILE, "a");
    if (!f) {
        perror("Erro ao abrir arquivo de livros para escrita");
        return;
    }
    /* CSV simples com ; como separador. */
    fprintf(f, "%d;%s;%s;%s;%s\n", b.id, b.title, b.author, b.category, b.notes);
    fclose(f);
    printf("Livro cadastrado com ID %d.\n", b.id);
}

static void list_books() {
    FILE *f = fopen(BOOKS_FILE, "r");
    if (!f) {
        printf("Nenhum livro cadastrado.\n");
        return;
    }
    char buf[MAX_LINE];
    printf("=== Livros cadastrados ===\n");
    while (fgets(buf, sizeof(buf), f)) {
        int id;
        char t[256], a[256], c[128], n[256];
        /* usamos sscanf com %[^;] para ler até ; */
        if (sscanf(buf, "%d;%255[^;];%255[^;];%127[^;];%255[^\n]\n", &id, t, a, c, n) >= 1) {
            printf("ID: %d\n  Título: %s\n  Autor: %s\n  Categoria: %s\n  Observações: %s\n", id,
                   (strlen(t)?t:"-"), (strlen(a)?a:"-"), (strlen(c)?c:"-"), (strlen(n)?n:"-"));
            printf("-----------------------------\n");
        }
    }
    fclose(f);
}

static void remove_book() {
    char idstr[32];
    read_input("Informe o ID do livro a remover: ", idstr, sizeof(idstr));
    int target = atoi(idstr);
    if (target <= 0) {
        printf("ID inválido.\n");
        return;
    }
    FILE *f = fopen(BOOKS_FILE, "r");
    if (!f) {
        printf("Arquivo de livros não existe.\n");
        return;
    }
    FILE *tmp = fopen("books.tmp", "w");
    if (!tmp) { fclose(f); perror("Erro"); return; }
    char buf[MAX_LINE];
    int found = 0;
    while (fgets(buf, sizeof(buf), f)) {
        int id;
        if (sscanf(buf, "%d;", &id) == 1 && id == target) {
            found = 1;
            continue; /* skip */
        }
        fputs(buf, tmp);
    }
    fclose(f); fclose(tmp);
    if (!found) {
        remove("books.tmp");
        printf("ID não encontrado.\n");
    } else {
        rename("books.tmp", BOOKS_FILE);
        printf("Livro removido.\n");
    }
}

/* --- User operations --- */
static void add_user() {
    User u;
    u.id = next_id_from_file(USERS_FILE);
    read_input("Nome: ", u.name, sizeof(u.name));
    do {
        read_input("Papel (admin/aluno): ", u.role, sizeof(u.role));
        for (char *p = u.role; *p; ++p) *p = (char)tolower(*p);
        if (strcmp(u.role, "admin")!=0 && strcmp(u.role, "aluno")!=0) {
            printf("Papel inválido. Use 'admin' ou 'aluno'.\n");
        } else break;
    } while (1);
    read_input("E-mail: ", u.email, sizeof(u.email));

    FILE *f = fopen(USERS_FILE, "a");
    if (!f) { perror("Erro ao abrir arquivo de usuários"); return; }
    fprintf(f, "%d;%s;%s;%s\n", u.id, u.name, u.role, u.email);
    fclose(f);
    printf("Usuário cadastrado com ID %d.\n", u.id);
}

static void list_users() {
    FILE *f = fopen(USERS_FILE, "r");
    if (!f) {
        printf("Nenhum usuário cadastrado.\n");
        return;
    }
    char buf[MAX_LINE];
    printf("=== Usuários cadastrados ===\n");
    while (fgets(buf, sizeof(buf), f)) {
        int id; char n[256], r[64], e[256];
        if (sscanf(buf, "%d;%255[^;];%63[^;];%255[^\n]\n", &id, n, r, e) >= 1) {
            printf("ID: %d\n  Nome: %s\n  Papel: %s\n  E-mail: %s\n", id,
                   (strlen(n)?n:"-"), (strlen(r)?r:"-"), (strlen(e)?e:"-"));
            printf("-----------------------------\n");
        }
    }
    fclose(f);
}

static void remove_user() {
    char idstr[32];
    read_input("Informe o ID do usuário a remover: ", idstr, sizeof(idstr));
    int target = atoi(idstr);
    if (target <= 0) {
        printf("ID inválido.\n");
        return;
    }
    FILE *f = fopen(USERS_FILE, "r");
    if (!f) {
        printf("Arquivo de usuários não existe.\n");
        return;
    }
    FILE *tmp = fopen("users.tmp", "w");
    if (!tmp) { fclose(f); perror("Erro"); return; }
    char buf[MAX_LINE];
    int found = 0;
    while (fgets(buf, sizeof(buf), f)) {
        int id;
        if (sscanf(buf, "%d;", &id) == 1 && id == target) {
            found = 1;
            continue; /* skip */
        }
        fputs(buf, tmp);
    }
    fclose(f); fclose(tmp);
    if (!found) {
        remove("users.tmp");
        printf("ID não encontrado.\n");
    } else {
        rename("users.tmp", USERS_FILE);
        printf("Usuário removido.\n");
    }
}

/* --- Simple About / License display --- */
static void about() {
    printf("\nSimpleLocalPanel\nDesenvolvedor: Darcio Ramires de Lima\nLicença: MIT (livre)\n");
    printf("Arquivos locais: %s, %s\n", BOOKS_FILE, USERS_FILE);
    printf("-----------------------------\n");
}

/* --- Main menu --- */
int main() {
    char opt[8];
    while (1) {
        printf("\n=== Painel Simples (local) ===\n");
        printf("1) Livros - Cadastrar\n");
        printf("2) Livros - Listar\n");
        printf("3) Livros - Remover\n");
        printf("4) Usuários - Cadastrar\n");
        printf("5) Usuários - Listar\n");
        printf("6) Usuários - Remover\n");
        printf("7) Sobre / Licença\n");
        printf("0) Sair\n");
        read_input("Escolha uma opção: ", opt, sizeof(opt));
        if (strcmp(opt, "1")==0) add_book();
        else if (strcmp(opt, "2")==0) list_books();
        else if (strcmp(opt, "3")==0) remove_book();
        else if (strcmp(opt, "4")==0) add_user();
        else if (strcmp(opt, "5")==0) list_users();
        else if (strcmp(opt, "6")==0) remove_user();
        else if (strcmp(opt, "7")==0) about();
        else if (strcmp(opt, "0")==0) { printf("Encerrando...\n"); break; }
        else printf("Opção inválida.\n");
    }
    return 0;
}
