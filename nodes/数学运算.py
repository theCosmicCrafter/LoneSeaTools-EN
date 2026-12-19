import ast
import math

class AnyType(str):
    def __ne__(self, __value: object) -> bool:
        return False

any = AnyType("*")

HELP_TEXT = """┌─────────────────────────────┐
│         Mathematical Operations Goohai — Expression Usage        │
└─────────────────────────────┘

【Input variables】
  a, b, c, d, f  (supports int / float / numeric string)

【Arithmetic operators】
  +   Addition        a + b
  -   Subtraction        a - b
  *   Multiplication        a * b
  /   Division        a / b          → Floating point result
  //  Floor Division        a // b         → Round down
  %   Modulo        a % b
  **  Exponentiation      a ** 10        → a to the power of 10

【Comparison operators】
  ==  Equal        a == b  → True:1 / False:0
  != Not equal a != b
  >   Greater than        a > b
  <   Less than        a < b
  >=  Greater than or equal    a >= b
  <=  Less than or equal    a <= b

【Logical operators】
  and  AND         (a>0) and (b>0)
  or   OR         (a>0) or (b>0)
  not  NOT         not(a>0)

【Math functions — Rounding functions】
  ceil(x)    Ceiling         ceil(a)
  floor(x)   Floor (round down)        floor(a)
  trunc(x)   Truncate decimals        trunc(a)


【Bitwise operators】
  &   Bitwise AND      int(a) & int(b)
  |   Bitwise OR      int(a) | int(b)
  ^   Bitwise XOR    int(a) ^ int(b)
  ~   Bitwise NOT    ~int(a)
  <<  Left shift        int(a) << int(b)
  >>  Right shift        int(a) >> int(b)

【Built-in functions】
  abs(x)          Absolute value          abs(a)
  round(x)        Round half up        round(a)
  round(x, n)     Retain n decimal places     round(a, 2)
  min(a, b, ...)  minimum          min(a, b, c)
  max(a, b, ...)  maximum          max(a, b, c)
  pow(x, y)       Power operation          pow(a, 10)
  int(x)          convert to integer          int(a)
  float(x)        Convert to float          float(a)
  sum([...])      Sum            sum([a, b, c])

【Math functions — Trigonometric functions】
  sin(x)     Sine            sin(a)
  cos(x)     Cosine            cos(a)
  tan(x)     Tangent            tan(a)
  asin(x)    Arcsine          asin(a)
  acos(x)    Arccosine          acos(a)
  atan(x)    Arctangent          atan(a)
  atan2(y,x)  Two-argument arctangent      atan2(a, b)
  sinh(x)    Hyperbolic sine        sinh(a)
  cosh(x)    Hyperbolic cosine        cosh(a)
  tanh(x)    Hyperbolic tangent        tanh(a)

【Math functions — Logarithms and exponents】
  sqrt(x)    Square root          sqrt(a)
  exp(x)     e to the power of x     exp(a)
  log(x)     natural log ln     log(a)
  log(x, b)  logarithm with specified base    log(a, 10)
  log2(x)    logarithm base 2     log2(a)
  log10(x)   logarithm base 10    log10(a)
  pow(x, y)  Power operation (returns float) pow(a, 2)

【Math functions — Other functions】
  fabs(x)    Absolute value (returns float)  fabs(a)
  fmod(x,y)  Floating-point remainder         fmod(a, b)
  fsum([...]) Precise floating-point sum     fsum([a, b])
  copysign(x,y) Assign sign of y to x  copysign(a, b)
  hypot(x, y) Euclidean distance     hypot(a, b)
  degrees(x) radians to degrees        degrees(a)
  radians(x) Degrees to radians        radians(a)
  isnan(x)   whether NaN        isnan(a)  → 1/0
  isinf(x)   whether infinity      isinf(a)  → 1/0
  isfinite([0,0],[a,b])
  prod([...])(x) Is finite number     isfinite(a) → 1/0
  factorial(x) Factorial            factorial(int(a))
  gcd(x, y)  Greatest common divisor        gcd(int(a), int(b))
  dist([...],[...]) distance between two points   dist list product         prod([a, b, c])

【Mathematical constants】
  pi         Pi 3.141592653589793
  e          Euler's number 2.718281828459045
  tau        2π = 6.283185307179586

【Common examples】
  a**10                  a to the power of 10
  sqrt(a**2 + b**2)      Pythagorean theorem
  round(a/b * 100, 2)    Percentage retained to 2 decimal places
  max(a, b, c)           maximum of three
  min(a, b) * 0.5        half of the minimum
  int(a) | int(b)        bitwise OR
  (a + b + c) / 3        mean_value
  log(a, 2)              logarithm base 2
  radians(a)             Degrees to radians
  a if a > b else b      Ternary expression"""

class MathExpressionNode:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "value_1": ("STRING", {"default": "", "placeholder": "Example: a+b*c, round(c/a)"}),
                "value_2": ("STRING", {"default": "", "placeholder": "Example: (a+c-d*f)//2"}),
            },
            "optional": {
                "a": (any, {"default": 0, "forceInput": True}),
                "b": (any, {"default": 0, "forceInput": True}),
                "c": (any, {"default": 0, "forceInput": True}),
                "d": (any, {"default": 0, "forceInput": True}),
                "f": (any, {"default": 0, "forceInput": True}),
            }
        }

    RETURN_TYPES = ("INT", "FLOAT", "INT", "FLOAT", "STRING")
    RETURN_NAMES = ("Integer 1", "Float 1", "Integer 2", "Float 2", "? Help")
    FUNCTION = "calculate"
    CATEGORY = "💧 Goohai Toolbox/Value"
    OUTPUT_NODE = False

    @staticmethod
    def to_number(value):
        if value is None:
            return 0.0
        if isinstance(value, str):
            expression = value.strip()
            if not expression:
                return 0.0
            # Input may receive ratio strings or full-width math symbols, e.g., 3:4, 3：4, 3×4.
            expression = (expression
                          .replace(":", "/")
                          .replace("：", "/")
                          .replace("／", "/")
                          .replace("×", "*")
                          .replace("＊", "*")
                          .replace("＋", "+")
                          .replace("－", "-")
                          .replace("−", "-")
                          .replace("（", "(")
                          .replace("）", ")"))
            try:
                tree = ast.parse(expression, mode="eval")
                return float(MathExpressionNode._eval_numeric_expression(tree.body))
            except (SyntaxError, TypeError, ValueError, ZeroDivisionError, OverflowError):
                return 0.0
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _eval_numeric_expression(node):
        """Evaluate only a numeric arithmetic expression; names/calls are rejected."""
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = MathExpressionNode._eval_numeric_expression(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp):
            left = MathExpressionNode._eval_numeric_expression(node.left)
            right = MathExpressionNode._eval_numeric_expression(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.FloorDiv):
                return left // right
            if isinstance(node.op, ast.Mod):
                return left % right
            if isinstance(node.op, ast.Pow):
                return left ** right
        raise ValueError("Not a Computable Numeric Expression")

    def calculate(self, value_1, value_2, a=0, b=0, c=0, d=0, f=0):
        # Return default value + help text when both expressions are empty
        if not value_1 and not value_2:
            return (0, 0.0, 0, 0.0, HELP_TEXT)

        a = self.to_number(a)
        b = self.to_number(b)
        c = self.to_number(c)
        d = self.to_number(d)
        f = self.to_number(f)

        # Build safe dictionary containing variables and built-in functions
        safe_dict = {
            'a': a, 'b': b, 'c': c, 'd': d, 'f': f,
            'abs': abs, 'round': round, 'min': min, 'max': max,
            'pow': pow, 'int': int, 'float': float,
            'math': math,
            'sum': sum,
            'sqrt': math.sqrt,
            'sin': math.sin, 'cos': math.cos, 'tan': math.tan,
            'log': math.log, 'log10': math.log10,
            'pi': math.pi, 'e': math.e
        }

        # Add all public functions and constants of math module to dictionary with short names
        # This allows using ceil(a) directly in expressions without needing math.ceil(a)
        for name in dir(math):
            if name.startswith('_'):
                continue
            obj = getattr(math, name)
            # Add callable functions and constants (value)
            if callable(obj) or isinstance(obj, (int, float)):
                # If name not yet in dictionary (avoid overwriting explicitly defined ones like 'sqrt')
                if name not in safe_dict:
                    safe_dict[name] = obj

        integer_1, float_1, integer_2, float_2 = 0, 0.0, 0, 0.0

        if value_1:
            try:
                result1 = eval(value_1, {"__builtins__": {}}, safe_dict)
                float_1 = float(result1)
                integer_1 = int(round(float_1))
            except Exception as ex:
                raise ValueError(f"Value 1 calculation error: {str(ex)}")

        if value_2:
            try:
                result2 = eval(value_2, {"__builtins__": {}}, safe_dict)
                float_2 = float(result2)
                integer_2 = int(round(float_2))
            except Exception as ex:
                raise ValueError(f"Value 2 calculation error: {str(ex)}")

        return (integer_1, float_1, integer_2, float_2, HELP_TEXT)

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        def _norm(v):
            if v is None:
                return 0.0
            try:
                return float(v)
            except (TypeError, ValueError):
                return 0.0

        value_1 = kwargs.get("value_1", "")
        value_2 = kwargs.get("value_2", "")
        a = cls.to_number(kwargs.get("a", 0))
        b = cls.to_number(kwargs.get("b", 0))
        c = cls.to_number(kwargs.get("c", 0))
        d = cls.to_number(kwargs.get("d", 0))
        f = cls.to_number(kwargs.get("f", 0))

        return f"{value_1}|{value_2}|{a:.10g}|{b:.10g}|{c:.10g}|{d:.10g}|{f:.10g}"

# Node registration
NODE_CLASS_MAPPINGS = {
    "数学运算_孤海": MathExpressionNode
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "数学运算_孤海": "Math Operation Goohai"
}
