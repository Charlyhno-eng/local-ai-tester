#pragma once

// MiniRequest tries candidate pieces before committing one. Copying this small
// state lets a token cross several grammar boundaries without buffering output.
typedef enum {
    CHOICE, LETTER, DOT, TEXT, PYTHON, C_START, ANGLE, HEADER, SPACE,
    AFTER_INCLUDE, PARAM, BRACE, BODY, SLASH, END, DONE
} Stage;

typedef struct {
    Stage stage, next;
    const char *literal;
    unsigned depth, length;
    char header[16];
} Answer;

static void expect(Answer *a, const char *text, Stage next) {
    a->stage = TEXT;
    a->literal = text;
    a->next = next;
}

static bool header_byte(Answer *a, char c) {
    static const char *names[] = {
        "assert.h>", "complex.h>", "ctype.h>", "errno.h>", "fenv.h>", "float.h>",
        "inttypes.h>", "iso646.h>", "limits.h>", "locale.h>", "math.h>", "setjmp.h>",
        "signal.h>", "stdalign.h>", "stdarg.h>", "stdatomic.h>", "stdbool.h>",
        "stddef.h>", "stdint.h>", "stdio.h>", "stdlib.h>", "stdnoreturn.h>",
        "string.h>", "tgmath.h>", "threads.h>", "time.h>", "uchar.h>", "wchar.h>",
        "wctype.h>"
    };
    if (a->length >= sizeof a->header) return false;
    a->header[a->length++] = c;
    for (size_t i = 0; i < sizeof names / sizeof *names; i++) {
        if (!strncmp(names[i], a->header, a->length)) {
            if (c == '>') a->stage = SPACE;
            return true;
        }
    }
    return false;
}

static bool consume(Answer *a, char c) {
    bool blank = c == ' ' || c == '\t' || c == '\n';
    switch (a->stage) {
    case CHOICE:
        if (c == ' ') { a->stage = LETTER; return true; }
        // fall through
    case LETTER:
        a->stage = DOT;
        return c >= 'A' && c <= 'D';
    case DOT:
        a->stage = DONE;
        return c == '.';
    case TEXT:
        if (c != *a->literal++) return false;
        if (!*a->literal) a->stage = a->next;
        return true;
    case PYTHON:
        if (c == '`') expect(a, "``", DONE);
        return c != '#';
    case SPACE:
        a->stage = AFTER_INCLUDE;
        return blank;
    case AFTER_INCLUDE:
        if (blank) return true;
        // fall through
    case C_START:
        a->length = 0;
        if (c == '#') expect(a, "include", ANGLE);
        else if (c == 'i') expect(a, "nt solve(", PARAM);
        else return false;
        return true;
    case ANGLE:
        if (c == '<') a->stage = HEADER;
        return c == ' ' || c == '<';
    case HEADER:
        return header_byte(a, c);
    case PARAM:
        if (c == ')') {
            a->stage = BRACE;
            return a->length > 0;
        }
        a->length++;
        return c != '(' && c != '\n';
    case BRACE:
        if (blank) return true;
        if (c != '{') return false;
        a->depth = 1;
        a->stage = BODY;
        return true;
    case BODY:
        if (c == '{') a->depth++;
        if (c == '}' && --a->depth == 0) a->stage = END;
        if (c == '/') a->stage = SLASH;
        return c != '`';
    case SLASH:
        a->stage = BODY;
        return !strchr("/*`{}", c);
    case END:
        if (blank) return true;
        expect(a, "``", DONE);
        return c == '`';
    case DONE:
        return false;
    }
    return false;
}

static int accept_piece(const char *piece, bool commit, void *data) {
    Answer *state = data, trial = *state;
    if (!*piece) return -1;
    for (; *piece; ++piece)
        if (!consume(&trial, *piece)) return -1;
    if (commit) *state = trial;
    return trial.stage == DONE;
}

static MiniResult request(char mode, const char *question, int limit, atomic_bool *cancel,
                          MiniOutput output, void *data) {
    Answer a = {.stage = CHOICE};
    MiniRequest req = {.limit = limit, .state = &a};
    if (mode == 'q' || mode == 'Q') req.sparse = true;
    if (mode == 'x') expect(&a, "```c\n", C_START);
    if (mode == 'y') expect(&a, "```python\ndef solve(x):", PYTHON);
    if (req.sparse || mode == 'x' || mode == 'y') req.filter = accept_piece;
    return mini_engine_request(engine, question, &req, cancel, output, data);
}
