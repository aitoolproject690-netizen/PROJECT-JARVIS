"""A deliberately small, safe arithmetic tool for JARVIS."""
import ast
from decimal import Decimal, InvalidOperation


class CalculationError(ValueError):
    pass


def _evaluate(node, depth=0) -> Decimal:
    if depth > 20:
        raise CalculationError("Expression is too complex.")
    if isinstance(node, ast.Expression):
        return _evaluate(node.body, depth + 1)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        value = Decimal(str(node.value))
        if not value.is_finite() or abs(value) > Decimal("1000000000000000000"):
            raise CalculationError("Number is outside the supported range.")
        return value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _evaluate(node.operand, depth + 1)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp) and isinstance(
        node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)
    ):
        left = _evaluate(node.left, depth + 1)
        right = _evaluate(node.right, depth + 1)
        if isinstance(node.op, ast.Add):
            result = left + right
        elif isinstance(node.op, ast.Sub):
            result = left - right
        elif isinstance(node.op, ast.Mult):
            result = left * right
        elif isinstance(node.op, ast.Div):
            if right == 0:
                raise CalculationError("Cannot divide by zero.")
            result = left / right
        elif isinstance(node.op, ast.FloorDiv):
            if right == 0:
                raise CalculationError("Cannot divide by zero.")
            result = left // right
        elif isinstance(node.op, ast.Mod):
            if right == 0:
                raise CalculationError("Cannot divide by zero.")
            result = left % right
        else:
            if right != right.to_integral_value() or abs(right) > 8:
                raise CalculationError("Power must be a whole number from -8 to 8.")
            result = left ** int(right)
        if not result.is_finite() or abs(result) > Decimal("1000000000000000000"):
            raise CalculationError("Result is outside the supported range.")
        return result
    raise CalculationError("Only basic arithmetic is supported.")


def calculate(expression: str) -> str:
    """Evaluate numeric arithmetic without eval(), imports, names, or function calls."""
    if not isinstance(expression, str) or not expression or len(expression) > 100:
        raise CalculationError("Invalid calculation.")
    try:
        tree = ast.parse(expression, mode="eval")
        result = _evaluate(tree)
    except (SyntaxError, InvalidOperation, ArithmeticError, ValueError) as exc:
        if isinstance(exc, CalculationError):
            raise
        raise CalculationError("I could not calculate that expression.") from exc
    normalized = result.normalize()
    if normalized == normalized.to_integral_value():
        return str(int(normalized))
    return format(normalized, "f")
