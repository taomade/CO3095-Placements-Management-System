"""Mutation analysis for src/placement_monitoring.py (Lecture 9 operators).

Makes one small change (a mutant) at a time in memory, runs the tests, and
reports whether any test fails. The source file itself is never edited.

Operators:
    ABS  absolute value insertion          x - y   -> abs(x - y)
    AOR  arithmetic operator replacement   +  -> -,  *  -> /  (and back)
    ROR  relational operator replacement   <  -> <=,  ==  -> !=,  in -> not in
    COR  conditional operator replacement  and -> or, if c -> if True / if False
    UOI  unary operator insertion          if c -> if not c,  return n -> -n
    SVR  scalar variable replacement       missed -> cancelled

Mutation score = killed / (total - equivalent)

Run from the project root:
    python -m lew30.test.whitebox.mutation_testing.mutation_score
    python -m lew30.test.whitebox.mutation_testing.mutation_score --only-mutation-tests
"""

import ast
import copy
import importlib
import os
import signal
import sys
import unittest
from collections import Counter

import src.placement_monitoring as target

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), *[".."] * 4))
PACKAGE = "lew30.test."
SUITES = (
    PACKAGE + "blackbox.specification_based.test_monitoring_spec",
    PACKAGE + "blackbox.random_based.test_monitoring_random",
    PACKAGE + "whitebox.statement_branch_condition_loop.test_monitoring_whitebox",
    PACKAGE + "whitebox.symbolic_concolic.test_monitoring_symbolic",
)
MUTATION_SUITE = PACKAGE + "whitebox.mutation_testing.test_monitoring_mutation"
TIMEOUT_SECONDS = 10

AOR = {ast.Add: [ast.Sub], ast.Sub: [ast.Add], ast.Mult: [ast.Div], ast.Div: [ast.Mult]}
ROR = {
    ast.Lt: [ast.LtE, ast.GtE], ast.LtE: [ast.Lt, ast.Gt],
    ast.Gt: [ast.GtE, ast.LtE], ast.GtE: [ast.Gt, ast.Lt],
    ast.Eq: [ast.NotEq], ast.NotEq: [ast.Eq],
    ast.Is: [ast.IsNot], ast.IsNot: [ast.Is],
    ast.In: [ast.NotIn], ast.NotIn: [ast.In],
}
# Pairs of same-typed variables a programmer could plausibly mix up.
SVR = {
    "missed": "cancelled", "cancelled": "overdue", "overdue": "missed",
    "done": "attempted", "attempted": "done", "total_weight": "weighted",
    "other_weight": "weight", "date_from": "date_to", "date_to": "date_from",
    "tutor": "employer", "employer": "tutor", "visit_date": "current_date",
    "new_date": "current_date", "first": "second", "second": "first",
}

# Mutants that no test can kill, because the program still behaves the same.
# Each one was reviewed by hand. Key: (line, source text, change). If the
# source file changes, the line numbers must be reviewed again.
EQUIVALENT = {
    # A missing file raises OSError in open(), which also returns [].
    (38, "not os.path.exists(path)", "if c -> if False"),
    # An equal date has already been refused by the same-date check above.
    (170, "str(earlier[0].get('visit_date', '')) >= visit_date", "GtE -> Gt"),
    # A reversed date range matches no visit, so the result is [] anyway.
    (258, "date_from is not None and date_to is not None and (date_from > date_to)", "if c -> if False"),
    (258, "date_from", "date_from -> date_to"),
    (258, "date_to", "date_to -> date_from"),
    # Replacing a date with an equal date changes nothing.
    (439, "day > last_completed", "Gt -> GtE"),
    # Capping a mark of exactly 39 at 39 changes nothing.
    (606, "mark > 39", "Gt -> GtE"),
    # With no completed visits the rate is 0.0 whether or not it is calculated.
    (695, "attempted", "attempted -> done"),
}


def names_in(function):
    """Every variable name that is assigned or passed in to a function."""
    found = {arg.arg for arg in function.args.args}
    found.update(n.id for n in ast.walk(function)
                 if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
    return found


def variants(node, scope):
    """Yield (operator, change, edit) for each mutant of one syntax node."""
    if isinstance(node, ast.BinOp):
        for new in AOR.get(type(node.op), []):
            yield "AOR", "{} -> {}".format(type(node.op).__name__, new.__name__), ("op", new())
        if isinstance(node.op, ast.Sub):
            yield "ABS", "x -> abs(x)", ("abs", None)
    elif isinstance(node, ast.AugAssign):
        for new in AOR.get(type(node.op), []):
            yield "AOR", "{}= -> {}=".format(type(node.op).__name__, new.__name__), ("op", new())
    elif isinstance(node, ast.Compare):
        for index, op in enumerate(node.ops):
            for new in ROR.get(type(op), []):
                yield "ROR", "{} -> {}".format(type(op).__name__, new.__name__), ("cmp", (index, new()))
    elif isinstance(node, ast.BoolOp):
        new = ast.Or if isinstance(node.op, ast.And) else ast.And
        yield "COR", "{} -> {}".format(type(node.op).__name__, new.__name__), ("op", new())
    elif isinstance(node, ast.If):
        yield "COR", "if c -> if True", ("test", ast.Constant(True))
        yield "COR", "if c -> if False", ("test", ast.Constant(False))
        yield "UOI", "if c -> if not c", ("test", ast.UnaryOp(ast.Not(), node.test))
    elif isinstance(node, ast.Return) and isinstance(node.value, (ast.Attribute, ast.BinOp)):
        yield "UOI", "return n -> return -n", ("value", ast.UnaryOp(ast.USub(), node.value))
    elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
        other = SVR.get(node.id)
        if other in scope:
            yield "SVR", "{} -> {}".format(node.id, other), ("id", other)


def apply_edit(node, edit):
    """Change a copied node in place."""
    kind, value = edit
    if kind == "cmp":
        node.ops[value[0]] = value[1]
    elif kind == "abs":
        inner = ast.BinOp(node.left, node.op, node.right)
        node.left = ast.Call(ast.Name("abs", ast.Load()), [inner], [])
        node.op, node.right = ast.Add(), ast.Constant(0)
    else:
        setattr(node, kind, value)


def generate_mutants(tree):
    """Yield (function, line, operator, source text, change, mutated tree)."""
    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    for function in functions:
        scope = names_in(function)
        for position, node in enumerate(ast.walk(function)):
            for operator, change, edit in variants(node, scope):
                mutated = copy.deepcopy(tree)
                twin = next(n for n in ast.walk(mutated) if isinstance(n, ast.FunctionDef)
                            and n.name == function.name)
                twin_node = next(n for i, n in enumerate(ast.walk(twin)) if i == position)
                text = ast.unparse(node.test if isinstance(node, ast.If) else node)
                apply_edit(twin_node, edit)
                ast.fix_missing_locations(mutated)
                yield function.name, node.lineno, operator, text, change, mutated


def on_timeout(signum, frame):
    raise TimeoutError("mutant ran for too long")


def is_killed(mutated, suite_modules):
    """Run the tests against one mutant. True if any test fails."""
    namespace = {"__name__": target.__name__, "__file__": target.__file__}
    exec(compile(mutated, target.__file__, "exec"), namespace)
    engine = namespace["PlacementMonitoringEngine"]
    for module in suite_modules:
        module.PlacementMonitoringEngine = engine
    loader = unittest.TestLoader()
    suite = unittest.TestSuite(loader.loadTestsFromModule(m) for m in suite_modules)
    result = unittest.TestResult()
    result.failfast = True
    if hasattr(signal, "SIGALRM"):  # not available on Windows
        signal.signal(signal.SIGALRM, on_timeout)
        signal.alarm(TIMEOUT_SECONDS)
    try:
        suite.run(result)
    finally:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(0)
    return not result.wasSuccessful()


def main():
    only_mutation = "--only-mutation-tests" in sys.argv
    names = (MUTATION_SUITE,) if only_mutation else SUITES + (MUTATION_SUITE,)
    if "--without-mutation-tests" in sys.argv:
        names = SUITES
    modules = [importlib.import_module(name) for name in names]
    with open(target.__file__, encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    if is_killed(tree, modules):
        sys.exit("The tests must pass on the original program first.")

    total, killed, equivalent, live = Counter(), Counter(), Counter(), []
    for function, line, operator, text, change, mutated in generate_mutants(tree):
        total[operator] += 1
        if is_killed(mutated, modules):
            killed[operator] += 1
        elif (line, text, change) in EQUIVALENT:
            equivalent[operator] += 1
        else:
            live.append("{}:{} {} [{}] {}".format(function, line, operator, text, change))

    print("{:<9}{:>7}{:>8}{:>12}{:>6}{:>9}".format(
        "Operator", "Total", "Killed", "Equivalent", "Live", "Score"))
    for name in ("ABS", "AOR", "ROR", "COR", "UOI", "SVR", "All"):
        t, k, q = ((sum(c.values()) for c in (total, killed, equivalent)) if name == "All"
                   else (total[name], killed[name], equivalent[name]))
        score = 100.0 * k / (t - q) if t > q else 0.0
        print("{:<9}{:>7}{:>8}{:>12}{:>6}{:>8.1f}%".format(name, t, k, q, t - k - q, score))
    for item in live:
        print("LIVE", item)


if __name__ == "__main__":
    main()
