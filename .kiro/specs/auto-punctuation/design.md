# Design Document: Auto-Punctuation

## Overview

When the user speaks, `webkitSpeechRecognition` returns raw lowercase text with no punctuation (e.g. `"hi im ritika what is your name"`). This feature intercepts that raw text in the Flask `/save` endpoint and runs it through a rule-based `correct_punctuation()` function before writing to `speech.txt` and generating G-code.

The correction is handled entirely server-side with no external API calls, no API key, and no internet connection required. The rules cover the essential capitalisation cases: first letter of the text, first letter after sentence-ending punctuation, and the standalone word "i".

The existing `text_to_gcode()` function already skips non-alpha characters, so any punctuation in the corrected text is safely ignored during G-code generation — no changes needed there.

---

## Architecture

```mermaid
graph TD
    A[Browser - webkitSpeechRecognition] -->|raw lowercase text via POST /save| B[Flask app.py]
    B --> C[correct_punctuation\nrule-based function]
    C --> D[speech.txt]
    C --> E[text_to_gcode]
    E --> F[gcode.txt]
```

---

## Sequence Diagrams

### Happy Path: Speech → Corrected Text → G-code

```mermaid
sequenceDiagram
    participant Browser
    participant Flask

    Browser->>Flask: POST /save { speech: "hi i went to the shop. i bought milk" }
    Flask->>Flask: correct_punctuation(raw_text)
    Flask->>Flask: write speech.txt
    Flask->>Flask: text_to_gcode(corrected_text)
    Flask->>Flask: write gcode.txt
    Flask-->>Browser: { "status": "saved" }
```

---

## Components and Interfaces

### Component 1: `correct_punctuation` (new, in `app.py`)

**Purpose**: Takes raw lowercase unpunctuated text and returns text with correct capitalisation applied via deterministic rules.

**Interface**:
```python
def correct_punctuation(raw_text: str) -> str:
    """
    Args:
        raw_text: lowercase, unpunctuated speech transcript
    Returns:
        Text with capitalisation applied by rule:
          1. First character of the entire string capitalised
          2. First character after any . ! ? capitalised
          3. Standalone "i" replaced with "I"
    """
```

**Responsibilities**:
- Capitalise the first letter of the entire text
- Capitalise the first letter following any sentence-ending punctuation (`.`, `!`, `?`)
- Replace standalone `i` (whole word) with `I`
- Return an empty string unchanged

---

### Component 2: `/save` endpoint (modified, in `app.py`)

**Purpose**: Orchestrates receive → correct → persist → convert.

**Interface** (unchanged from caller's perspective):
```
POST /save
Body: { "speech": "<raw text>" }
Response: { "status": "saved" }
```

**Change**: Insert `correct_punctuation(speech)` call between receiving `speech` and writing `speech.txt`.

---

### Component 3: Frontend (`index.html`) — no changes required

The browser sends raw text exactly as before. Punctuation correction is transparent to the frontend.

---

## Data Models

No new data models are required. The function operates on plain Python strings.

---

## Key Functions with Formal Specifications

### `correct_punctuation(raw_text)`

```python
def correct_punctuation(raw_text: str) -> str:
```

**Preconditions:**
- `raw_text` is a non-None string (may be empty)

**Postconditions:**
- Returns a string (never raises)
- If `raw_text` is empty or whitespace-only, returns it unchanged
- The first alphabetic character of the result is uppercase
- Every alphabetic character immediately following `. `, `! `, or `? ` is uppercase
- Every occurrence of the whole word `i` (case-insensitive) is replaced with `I`
- No external calls or side effects

**Loop Invariants:**
- During character-by-character scan: all characters before the current index have already had capitalisation rules applied

---

## Algorithmic Pseudocode

### Main Correction Algorithm

```pascal
PROCEDURE correct_punctuation(raw_text)
  INPUT: raw_text : String
  OUTPUT: corrected : String

  SEQUENCE
    IF raw_text IS empty OR whitespace-only THEN
      RETURN raw_text
    END IF

    // Rule 3: capitalise standalone "i"
    text ← replace_whole_word(raw_text, "i", "I")

    // Rules 1 & 2: capitalise after sentence boundaries
    result ← []
    capitalise_next ← TRUE   // Rule 1: first character

    FOR each char IN text DO
      IF capitalise_next AND char IS alphabetic THEN
        result.append(char.upper())
        capitalise_next ← FALSE
      ELSE
        result.append(char)
      END IF

      IF char IN {'.', '!', '?'} THEN
        capitalise_next ← TRUE
      END IF
    END FOR

    RETURN join(result)
  END SEQUENCE
END PROCEDURE
```

**Loop Invariant**: At the start of each iteration, `capitalise_next` correctly reflects whether the next alphabetic character should be uppercased based on all previously processed characters.

### Modified `/save` Endpoint Algorithm

```pascal
PROCEDURE save_endpoint()
  INPUT: HTTP POST body { speech: String }
  OUTPUT: HTTP JSON { status: "saved" }

  SEQUENCE
    data ← parse_json(request.body)
    raw_speech ← data["speech"]

    corrected_speech ← correct_punctuation(raw_speech)

    write_file("speech.txt", corrected_speech)
    gcode ← text_to_gcode(corrected_speech)
    write_file("gcode.txt", gcode)

    RETURN { "status": "saved" }
  END SEQUENCE
END PROCEDURE
```

---

## Example Usage

```python
# Input from browser
raw = "hi i went to the shop. i bought milk"

corrected = correct_punctuation(raw)
# → "Hi I went to the shop. I bought milk"

# Another example with multiple sentences
raw2 = "i am here. what is your name? i don't know"
corrected2 = correct_punctuation(raw2)
# → "I am here. What is your name? I don't know"

# Saved to speech.txt, then passed to text_to_gcode
# Punctuation chars (. ? !) are skipped (x_offset += 10)
# Only letters are plotted
```

---

## Correctness Properties

- For any string `s`, `correct_punctuation(s)` always returns a `str` and never raises.
- For any non-empty `s` whose first character is alphabetic, `correct_punctuation(s)[0].isupper()` is `True`.
- For any `s` containing the whole word `"i"`, the result contains `"I"` in its place.
- The corrected text, when passed to `text_to_gcode`, produces the same letter sequence as the raw text (punctuation is skipped by the existing `not char.isalpha()` guard).
- The `/save` endpoint response schema `{ "status": "saved" }` is unchanged — no frontend modifications needed.

---

## Error Handling

### Empty or Whitespace Input

**Condition**: `speech` field is an empty string or contains only spaces
**Response**: `correct_punctuation` returns the input unchanged
**Recovery**: `speech.txt` and `gcode.txt` are still written (empty/minimal content)

### Missing `speech` Key in Request Body

**Condition**: POST body does not contain `"speech"` key
**Response**: `KeyError` raised in `/save` endpoint (existing behaviour, unchanged)
**Recovery**: Flask returns a 500 error — no change from current behaviour

---

## Testing Strategy

### Unit Testing Approach

- `correct_punctuation("hi i am here")` → `"Hi I am here"`
- `correct_punctuation("hello. i went home")` → `"Hello. I went home"`
- `correct_punctuation("yes! i did it. i am happy")` → `"Yes! I did it. I am happy"`
- `correct_punctuation("")` → `""`
- `correct_punctuation("already Correct")` → `"Already Correct"` (first letter rule still applies)

### Property-Based Testing Approach

**Property Test Library**: `hypothesis`

- For any string `s`, `correct_punctuation(s)` always returns a `str` (never raises).
- For any non-empty string `s` starting with a letter, `correct_punctuation(s)[0].isupper()` is `True`.
- For any string `s`, `correct_punctuation(s).lower() == correct_punctuation(s.lower()).lower()` (rules are case-normalising, not case-destroying).

### Integration Testing Approach

- End-to-end: POST raw text to `/save`, read `speech.txt`, assert it starts with a capital letter.
- Verify `gcode.txt` is non-empty after a successful save.

---

## Performance Considerations

- The rule-based function is O(n) in the length of the input string with no I/O — effectively zero latency overhead compared to the previous LLM approach (~300–800 ms per call).
- No network dependency means the feature works fully offline.

---

## Security Considerations

- No external API calls — no data leaves the server.
- No API keys or credentials required.
- Input is treated as plain text only — never executed or eval'd.

---

## Dependencies

- No new dependencies required.
- Existing: `flask`, `webkitSpeechRecognition` (no version changes needed).
