#include <assert.h>
#include <string.h>
#include "engine.h"

static MiniEngine *engine;
#include "filter.h"

// Exercise the same filter callback as CPU-inference, without loading weights.
MiniResult mini_engine_request(MiniEngine *model, const char *answer, const MiniRequest *req,
                               atomic_bool *cancel, MiniOutput output, void *data) {
    (void)model;
    (void)cancel;
    (void)output;
    (void)data;
    assert(req->filter);
    assert(req->filter("", false, req->state) == -1);
    int expected = req->filter(answer, false, req->state);
    int status = 0;
    for (const char *p = answer; *p; ++p) {
        char piece[] = {*p, 0};
        status = req->filter(piece, true, req->state);
        if (status < 0) break;
    }
    assert(status == expected);
    return (MiniResult){.stats.tokens = status};
}

static int check(char mode, const char *text) {
    return request(mode, text, 128, NULL, NULL, NULL).stats.tokens;
}

int main(void) {
    assert(check('Q', " A.") == 1);
    assert(check('q', "B") == 0);
    assert(check('q', "E.") == -1);
    assert(check('q', "D. ") == -1);
    assert(check('x', "```c\n#include <stdint.h>\nint solve(int x) {{return x/2;}}\n```") == 1);
    assert(check('x', "```c\n#include <other.h>") == -1);
    assert(check('x', "```c\nint solve(int x) { /*") == -1);
    assert(check('y', "```python\ndef solve(x):\n return x\n```") == 1);
    assert(check('y', "```python\ndef solve(x):\n # comment") == -1);
    assert(check('y', "```python\ndef solve(x):\n return 1\n``") == 0);
}
