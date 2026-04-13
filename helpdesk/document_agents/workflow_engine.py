"""
Agent Workflow Engine - LlamaIndex-style multi-step document processing.

Supports:
- Sequential step execution
- State/memory between steps
- Conditional execution (safe AST-based expression evaluator)
- Variable substitution from previous steps
- Error handling (Continue/Stop/Retry)
- Background execution
- Detailed run logging
"""

import ast
import json
import re
import time
import traceback
import operator
import frappe
from frappe.utils import now_datetime
from helpdesk.document_agents.security import check_document_access

TOOL_REGISTRY = {}


def register_tool(name):
    """Decorator to register a function as an agent workflow tool."""
    def decorator(func):
        TOOL_REGISTRY[name] = func
        return func
    return decorator


def _load_builtin_tools():
    """Import and register all builtin tools."""
    from helpdesk.document_agents.document_processor import parse_document
    from helpdesk.document_agents.analysis_tools import (
        classify_document, summarize_document, extract_entities,
        extract_key_points, extract_comments, verify_document,
        custom_llm_query,
    )
    from helpdesk.document_agents.comparator import compare_documents

    TOOL_REGISTRY.update({
        "parse_document": parse_document,
        "classify_document": classify_document,
        "summarize_document": summarize_document,
        "extract_entities": extract_entities,
        "extract_key_points": extract_key_points,
        "extract_comments": extract_comments,
        "verify_document": verify_document,
        "custom_llm_query": custom_llm_query,
        "compare_documents": compare_documents,
    })


_load_builtin_tools()


# =============================================================================
# Variable Substitution
# =============================================================================

VAR_PATTERN = re.compile(r"\{\{\s*([^}]+?)\s*\}\}")


def _get_nested(obj, path):
    """Get nested value using dot notation. e.g. 'step1.result.category'"""
    parts = path.split(".")
    value = obj
    for part in parts:
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list) and part.isdigit():
            try:
                value = value[int(part)]
            except IndexError:
                return None
        else:
            try:
                value = getattr(value, part)
            except Exception:
                return None
        if value is None:
            return None
    return value


def _substitute_variables(data, state):
    """Replace {{variable}} placeholders in data with state values."""
    if isinstance(data, str):
        def replace(match):
            path = match.group(1).strip()
            val = _get_nested(state, path)
            if val is None:
                return match.group(0)
            return str(val) if not isinstance(val, (dict, list)) else json.dumps(val, ensure_ascii=False)
        return VAR_PATTERN.sub(replace, data)
    elif isinstance(data, dict):
        return {k: _substitute_variables(v, state) for k, v in data.items()}
    elif isinstance(data, list):
        return [_substitute_variables(item, state) for item in data]
    else:
        return data


# =============================================================================
# Safe Condition Evaluator (AST-based, no eval/exec)
# =============================================================================

# Only these AST node types are allowed
ALLOWED_AST_NODES = (
    ast.Expression, ast.BoolOp, ast.Compare, ast.Name,
    ast.Constant, ast.Attribute, ast.Subscript, ast.Index,
    ast.Tuple, ast.List, ast.Dict, ast.And, ast.Or, ast.Not,
    ast.UnaryOp, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt,
    ast.GtE, ast.In, ast.NotIn, ast.Is, ast.IsNot,
    ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Div,
    ast.Call, ast.Load, ast.Slice,
)

ALLOWED_FUNCTIONS = {
    "len": len, "int": int, "float": float, "str": str,
    "bool": bool, "min": min, "max": max, "abs": abs,
    "sum": sum, "any": any, "all": all,
}

OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Eq: operator.eq, ast.NotEq: operator.ne,
    ast.Lt: operator.lt, ast.LtE: operator.le,
    ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
    ast.Is: operator.is_, ast.IsNot: operator.is_not,
    ast.And: lambda a, b: a and b, ast.Or: lambda a, b: a or b,
    ast.Not: operator.not_,
}


class SafeEvalError(Exception):
    pass


def _safe_eval_node(node, state):
    """Recursively evaluate an AST node in a restricted manner."""
    if isinstance(node, ast.Expression):
        return _safe_eval_node(node.body, state)

    if isinstance(node, ast.Constant):
        return node.value

    if isinstance(node, ast.Name):
        if node.id == "state":
            return state
        if node.id in ALLOWED_FUNCTIONS:
            return ALLOWED_FUNCTIONS[node.id]
        if node.id == "True":
            return True
        if node.id == "False":
            return False
        if node.id == "None":
            return None
        raise SafeEvalError(f"Tanimsiz degisken: {node.id}")

    if isinstance(node, ast.Attribute):
        obj = _safe_eval_node(node.value, state)
        if isinstance(obj, dict):
            return obj.get(node.attr)
        if obj is None:
            return None
        allowed_attrs = {"status", "result", "value", "name", "id"}
        if node.attr.startswith("_") or node.attr not in allowed_attrs:
            try:
                return getattr(obj, node.attr)
            except AttributeError:
                return None
        return getattr(obj, node.attr, None)

    if isinstance(node, ast.Subscript):
        obj = _safe_eval_node(node.value, state)
        if isinstance(node.slice, ast.Constant):
            key = node.slice.value
        else:
            key = _safe_eval_node(node.slice, state)
        if isinstance(obj, dict):
            return obj.get(key)
        if isinstance(obj, (list, tuple, str)):
            try:
                return obj[key]
            except (IndexError, KeyError, TypeError):
                return None
        return None

    if isinstance(node, ast.List):
        return [_safe_eval_node(e, state) for e in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_safe_eval_node(e, state) for e in node.elts)
    if isinstance(node, ast.Dict):
        return {
            _safe_eval_node(k, state): _safe_eval_node(v, state)
            for k, v in zip(node.keys, node.values)
        }

    if isinstance(node, ast.BoolOp):
        op_fn = OPERATORS.get(type(node.op))
        if not op_fn:
            raise SafeEvalError(f"Desteklenmeyen bool op: {type(node.op).__name__}")
        result = _safe_eval_node(node.values[0], state)
        for val in node.values[1:]:
            result = op_fn(result, _safe_eval_node(val, state))
        return result

    if isinstance(node, ast.Compare):
        left = _safe_eval_node(node.left, state)
        for op_node, comparator in zip(node.ops, node.comparators):
            op_fn = OPERATORS.get(type(op_node))
            if not op_fn:
                raise SafeEvalError(f"Desteklenmeyen compare op: {type(op_node).__name__}")
            right = _safe_eval_node(comparator, state)
            if not op_fn(left, right):
                return False
            left = right
        return True

    if isinstance(node, ast.BinOp):
        op_fn = OPERATORS.get(type(node.op))
        if not op_fn:
            raise SafeEvalError(f"Desteklenmeyen binop: {type(node.op).__name__}")
        return op_fn(_safe_eval_node(node.left, state), _safe_eval_node(node.right, state))

    if isinstance(node, ast.UnaryOp):
        op_fn = OPERATORS.get(type(node.op))
        if not op_fn:
            raise SafeEvalError(f"Desteklenmeyen unaryop: {type(node.op).__name__}")
        return op_fn(_safe_eval_node(node.operand, state))

    if isinstance(node, ast.Call):
        func = _safe_eval_node(node.func, state)
        if func not in ALLOWED_FUNCTIONS.values():
            raise SafeEvalError("Fonksiyon cagrisi izin verilenlere sinirlidir")
        args = [_safe_eval_node(a, state) for a in node.args]
        kwargs = {kw.arg: _safe_eval_node(kw.value, state) for kw in node.keywords}
        return func(*args, **kwargs)

    raise SafeEvalError(f"Izin verilmeyen node tipi: {type(node).__name__}")


def _validate_ast(tree):
    """Walk the AST and ensure only allowed node types are present."""
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED_AST_NODES):
            raise SafeEvalError(f"Izin verilmeyen syntax: {type(node).__name__}")


def _evaluate_condition(condition_str, state):
    """
    Safely evaluate a Python-like condition using AST.

    Example: state['step_1']['category'] == 'MSDS'
    Example: state['step_1']['confidence'] > 0.8 and len(state) > 0
    """
    if not condition_str or not condition_str.strip():
        return True

    try:
        tree = ast.parse(condition_str, mode="eval")
        _validate_ast(tree)
        result = _safe_eval_node(tree, state)
        return bool(result)
    except SafeEvalError as e:
        frappe.logger("agent").warning(f"Kosul degerlendirilemedi: {e}")
        return False
    except Exception as e:
        frappe.logger("agent").warning(f"Kosul parse hatasi: {str(e)[:100]}")
        return False


# =============================================================================
# Workflow Run
# =============================================================================

class AgentWorkflow:
    """
    Execute a HD Document Workflow on a document.

    Similar to LlamaIndex AgentWorkflow but simplified for document processing.
    """

    def __init__(self, workflow_name, document_name, run_doc=None):
        self.workflow_name = workflow_name
        self.document_name = document_name
        self.workflow = frappe.get_doc("HD Document Workflow", workflow_name)
        self.state = {"document": document_name}
        self.logs = []
        self.run_doc = run_doc

    def _log(self, message, level="info"):
        timestamp = now_datetime().strftime("%H:%M:%S")
        line = f"[{timestamp}] {level.upper()}: {message}"
        self.logs.append(line)
        if level == "error":
            frappe.logger("agent").error(message)
        else:
            frappe.logger("agent").info(message)

    def _execute_step(self, step, step_index):
        """Execute a single workflow step and return its result."""
        self._log(f"Adim {step_index + 1}: {step.step_name} ({step.tool})")

        if step.condition:
            substituted = _substitute_variables(step.condition, self.state)
            if not _evaluate_condition(substituted, self.state):
                self._log(f"  Kosul saglanmadi, adim atlandi: {step.condition}")
                return {"skipped": True, "reason": "condition_not_met"}

        tool_fn = TOOL_REGISTRY.get(step.tool)
        if not tool_fn:
            raise ValueError(f"Bilinmeyen tool: {step.tool}")

        params = {}
        if step.parameters:
            try:
                raw_params = json.loads(step.parameters)
                params = _substitute_variables(raw_params, self.state)
            except json.JSONDecodeError as e:
                raise ValueError(f"Parametre JSON hatasi: {e}")

        if "document" not in params and "document_a" not in params:
            params["document"] = self.document_name

        max_attempts = 3 if step.on_error == "Retry" else 1
        last_error = None

        for attempt in range(max_attempts):
            try:
                if attempt > 0:
                    self._log(f"  Yeniden deneme {attempt}/{max_attempts - 1}")
                    time.sleep(2)

                result = tool_fn(**params)
                self._log(f"  Tamamlandi: {step.step_name}")
                return result
            except Exception as e:
                last_error = str(e)[:500]
                self._log(f"  Hata (deneme {attempt + 1}): {last_error}", level="error")

        if step.on_error == "Continue":
            self._log(f"  Hata devam kararIyla atlandi")
            return {"error": last_error, "skipped_on_error": True}
        else:
            raise RuntimeError(f"Adim '{step.step_name}' basarisiz: {last_error}")

    def run(self):
        """Execute all workflow steps and update the run record."""
        if self.run_doc:
            self.run_doc.db_set({
                "status": "Running",
                "started_at": now_datetime(),
                "total_steps": len(self.workflow.steps),
            })

        self._log(f"Workflow baslatildi: {self.workflow_name}")
        self._log(f"Dokuman: {self.document_name}")

        try:
            for i, step in enumerate(self.workflow.steps):
                step_result = self._execute_step(step, i)
                step_key = re.sub(r"\W+", "_", step.step_name.lower()) or f"step_{i+1}"
                self.state[step_key] = step_result
                self.state[f"step_{i+1}"] = step_result

                if self.run_doc:
                    self.run_doc.db_set({
                        "current_step": i + 1,
                        "state": json.dumps(self.state, ensure_ascii=False, default=str)[:60000],
                        "logs": "\n".join(self.logs[-200:])[:60000],
                    })
                    frappe.db.commit()

            self._log("Workflow basariyla tamamlandi")

            if self.run_doc:
                self.run_doc.reload()
                self.run_doc.db_set({
                    "status": "Completed",
                    "completed_at": now_datetime(),
                    "state": json.dumps(self.state, ensure_ascii=False, default=str)[:60000],
                    "result": json.dumps({"state": self.state}, ensure_ascii=False, default=str)[:60000],
                    "logs": "\n".join(self.logs)[:60000],
                })
                frappe.db.commit()

            return {"status": "success", "state": self.state, "logs": self.logs}

        except Exception as e:
            error_msg = f"{str(e)[:500]}\n{traceback.format_exc()[:1000]}"
            self._log(f"WORKFLOW HATASI: {error_msg[:200]}", level="error")

            if self.run_doc:
                self.run_doc.reload()
                self.run_doc.db_set({
                    "status": "Error",
                    "completed_at": now_datetime(),
                    "error_message": str(e)[:500],
                    "logs": "\n".join(self.logs)[:60000],
                    "state": json.dumps(self.state, ensure_ascii=False, default=str)[:60000],
                })
                frappe.db.commit()

            return {"status": "error", "error": str(e), "state": self.state, "logs": self.logs}


# =============================================================================
# Public API
# =============================================================================

@frappe.whitelist()
def run_workflow(workflow_name, document_name, sync=False):
    """
    Run a workflow on a document.

    Args:
        workflow_name: HD Document Workflow name
        document_name: HD Document name
        sync: If True, run synchronously. Else, enqueue background job.
    """
    check_document_access(document_name, write=True)

    if not frappe.db.exists("HD Document Workflow", workflow_name):
        return {"error": f"Workflow bulunamadi: {workflow_name}"}

    if not frappe.db.exists("HD Document", document_name):
        return {"error": f"Dokuman bulunamadi: {document_name}"}

    run_doc = frappe.get_doc({
        "doctype": "HD Document Workflow Run",
        "workflow": workflow_name,
        "document": document_name,
        "status": "Queued",
        "triggered_by": frappe.session.user,
    })
    run_doc.flags.ignore_permissions = True
    run_doc.insert(ignore_permissions=True)
    frappe.db.commit()

    if sync:
        engine = AgentWorkflow(workflow_name, document_name, run_doc)
        result = engine.run()
        return {"run_name": run_doc.name, "result": result}
    else:
        frappe.enqueue(
            "helpdesk.document_agents.workflow_engine._run_workflow_job",
            workflow_name=workflow_name,
            document_name=document_name,
            run_name=run_doc.name,
            queue="long",
            timeout=1800,
        )
        return {"run_name": run_doc.name, "status": "queued"}


def _run_workflow_job(workflow_name, document_name, run_name):
    """Background job wrapper."""
    run_doc = frappe.get_doc("HD Document Workflow Run", run_name)
    engine = AgentWorkflow(workflow_name, document_name, run_doc)
    return engine.run()


@frappe.whitelist()
def get_available_tools():
    """List all available workflow tools."""
    return sorted(list(TOOL_REGISTRY.keys()))


@frappe.whitelist()
def get_workflow_status(run_name):
    """Get the current status of a workflow run."""
    run_doc = frappe.get_doc("HD Document Workflow Run", run_name)
    return {
        "name": run_doc.name,
        "status": run_doc.status,
        "current_step": run_doc.current_step,
        "total_steps": run_doc.total_steps,
        "started_at": run_doc.started_at,
        "completed_at": run_doc.completed_at,
        "error_message": run_doc.error_message,
    }
