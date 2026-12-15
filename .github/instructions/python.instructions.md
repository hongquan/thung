---
applyTo: "**/*.py"
---

# Python Development Instructions

## Import

Import statements go at the top of the file, not inside functions, except to resolve circular imports.

## Documentation

### Docstrings

Use **Sphinx-style** (reStructuredText) docstrings: `:param:`, `:returns:`, and `:raises:` on all public functions and methods. Omit `:type:`/`:rtype:` when type annotations are present. (Exception: DRF view docstrings are Markdown — see below.)

```python
def get_user(user_id: str) -> User | None:
    """Look up a user by ID.

    Why this function exists + non-obvious contract.

    :param user_id: Must be a valid UUID string.
    :returns: The user, or ``None`` when soft-deleted.
    :raises NotFoundError: When ``user_id`` does not exist in the store.
    :raises ValueError: When ``user_id`` is not a valid UUID.
    """
```

- Encouraged on every public module, class, function, and method; not required when overriding a well-known framework hook already documented upstream (e.g. DRF's ``perform_create``).
- First line is a one-sentence summary; blank line before the full description.
- Always document `:raises:` — callers depend on docstrings.
- Omit docstrings for private (``_prefixed``) helpers when the signature is self-explanatory.

### Comments

Do not add a comment when the code is already obvious, e.g. `# Topological sort using graphlib.TopologicalSorter` above `ts = TopologicalSorter(graph)`.

## Functions

- Do not define a method that does not use `self`; use a regular function to keep the code flat.
- No underscore-prefix convention for module-level constants. The only valid reason: the module exposes derived/public values that make the raw constant useless (e.g. `_keywords` in `markaz/fence/intents.py`).
- Do not make functions or variables private (underscore prefix) without a strong reason. Reserve it for functions that **mutate private state that must be called in a specific order**; pure transformers like `strip_urls(text: str) -> str` are public.

## Type System

### Type annotations

- Do not add `from __future__ import annotations`. Python 3.14 implements PEP 649, so annotations are evaluated lazily and forward references (classes and aliases defined later in the module) work without the import. Remove the import from any file you are editing.
- Annotate function parameters and return types.
- Avoid `Any`/`dict[str, Any]`, except as a return type whose data is not processed further (e.g. Django's `get_context_data()`).
- Return the narrowest type: prefer `TypedDict`/`NamedTuple`/`dataclass` over `dict[str, T]`.
- Avoid `object` as a parameter or return type; infer the concrete type from the default value, the body, or similar code in the same file.
- Prefer `tuple`/`frozenset` for immutable data; never use them in indexed Django fields (unordered → migrations regenerate).
- For parameters that are only looped over, use `Iterable[T]`/`Sequence[T]` instead of `list[T]` (parameters only; never return types or structure fields).
- Use `datetime`/`timedelta` instead of integer timestamps and durations.
- Do not use `setattr` — type checkers cannot see attributes it adds.
- Use `cast` where Django's metaprogramming defeats type inference, e.g. `user = cast(User | AnonymousUser, request.user)` (`django.contrib.auth` cannot know about our custom `User` from `umbrella.models`). Do not abuse casts — they hide real bugs.

### `hasattr` / `getattr`

Think twice before using them; the variable usually has a concrete type already.

- `getattr(settings, 'SOME_KEY')` → `settings.SOME_KEY`. A missing application setting is a developer mistake.
- `getattr(request, 'user', None)` → `request.user`. `HttpRequest` always has `user`; prefer type annotations:

```py
def some_view(request: HttpRequest) -> HttpResponse:
    user = request.user
    if user.is_authenticated:
        return HttpResponse(f'Hello {user.fullname}.')
    return HttpResponse('Hello guest.')
```

### Data validation

Validate data loaded from external sources (HTTP responses, files, Redis, `JSONField`) before use, using DRF serializers or Pydantic models. Pydantic provides type information (IDE autocomplete); DRF serializers fit better in DRF-based views.

## Coding Practices

### Hardcoded values

- Avoid comparing to literal strings; define a constant or `enum` (when the code allows it).
- HTTP methods/status codes: constants from `http`; weekdays/months: constants from `calendar`.
- No redundant `.value` when comparing a `StrEnum`/`TextChoices` member with a string.

### Duration constants

Durations and intervals are `datetime.timedelta`, not bare integers. The name describes the interval; the call carries the unit: `CACHE_TTL = timedelta(minutes=2)`, not `CACHE_TTL_SECONDS = 120`.

### Backward compatibility

- The Python version policy follows Ubuntu Server LTS: currently Python 3.14 (Ubuntu 26.04).
- Lazy annotations are the default (PEP 649) — see [Type annotations](#type-annotations).
- `except ValueError, OSError` (PEP 758) is valid Python 3.14+ syntax, not Python 2.

## Testing

- Prefer `pytest` functions over classes; use a class only for custom `setup`/`teardown` steps.
- `@pytest.mark.parametrize` only with literal parameter lists; complex expressions (e.g. `_mock_...()` calls) → separate test functions.
- No useless test cases, e.g. asserting a field equals the value just assigned to it.
- For stubs and patches, use `pytest-mock` (`mocker.patch`, `mocker.spy`). It tracks invocations (`.call_count`, `.call_args`, `.assert_called_once()`) so tests verify call behaviour without a manual `nonlocal` counter. Reach for `mocker.spy(...)` when only the call count matters; pass `return_value=` or `side_effect=` when the test needs to fake the return value or raise.
- Mock external services.
- Pure/deterministic helpers may be stubbed when the test exercises something other than the helper's own behaviour — cache branches, transient error paths, suppressing a slow parser. Feed real inputs when the test is *about* the helper itself; stubs that stand in for the unit under test hide real bugs.
- Session-scoped and shared fixtures live in `tests/conftest.py`, not in individual test modules; module-specific fixtures (a stub request, a pre-built client) stay next to the tests using them.
