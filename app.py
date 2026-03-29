import re
from flask import Flask, request, jsonify

app = Flask(__name__)


def correct_punctuation(raw_text: str) -> str:
    if not raw_text or not raw_text.strip():
        return raw_text

    # Capitalise standalone "i"
    text = re.sub(r'\bi\b', 'I', raw_text)

    # Capitalise first letter and first letter after . ! ?
    result = []
    capitalise_next = True
    for char in text:
        if capitalise_next and char.isalpha():
            result.append(char.upper())
            capitalise_next = False
        else:
            result.append(char)
        if char in '.!?':
            capitalise_next = True

    return ''.join(result)

@app.route("/")
def home():
    return open("index.html", encoding="utf-8").read()


# VECTOR LETTER DEFINITIONS (A-Z)
letters = {

"A":[[(0,0),(5,10),(10,0)],[(2,5),(8,5)]],
"B":[[(0,0),(0,10),(7,10),(9,8),(9,6),(7,5),(0,5)],
     [(0,5),(7,5),(9,3),(9,1),(7,0),(0,0)]],
"C":[[(10,10),(0,10),(0,0),(10,0)]],
"D":[[(0,0),(0,10),(7,10),(10,7),(10,3),(7,0),(0,0)]],
"E":[[(10,10),(0,10),(0,0),(10,0)],[(0,5),(7,5)]],
"F":[[(0,0),(0,10),(10,10)],[(0,5),(7,5)]],
"G":[[(10,10),(0,10),(0,0),(10,0),(10,5),(5,5)]],
"H":[[(0,0),(0,10)],[(10,0),(10,10)],[(0,5),(10,5)]],
"I":[[(5,0),(5,10)]],
"J":[[(10,10),(10,2),(8,0),(2,0),(0,2)]],
"K":[[(0,0),(0,10)],[(10,10),(0,5),(10,0)]],
"L":[[(0,10),(0,0),(10,0)]],
"M":[[(0,0),(0,10),(5,5),(10,10),(10,0)]],
"N":[[(0,0),(0,10),(10,0),(10,10)]],
"O":[[(0,0),(0,10),(10,10),(10,0),(0,0)]],
"P":[[(0,0),(0,10),(8,10),(10,8),(10,6),(8,5),(0,5)]],
"Q":[[(0,0),(0,10),(10,10),(10,0),(0,0)],[(6,2),(10,-2)]],
"R":[[(0,0),(0,10),(8,10),(10,8),(10,6),(8,5),(0,5)],
     [(0,5),(10,0)]],
"S":[[(10,10),(0,10),(0,5),(10,5),(10,0),(0,0)]],
"T":[[(0,10),(10,10)],[(5,10),(5,0)]],
"U":[[(0,10),(0,2),(2,0),(8,0),(10,2),(10,10)]],
"V":[[(0,10),(5,0),(10,10)]],
"W":[[(0,10),(2,0),(5,6),(8,0),(10,10)]],
"X":[[(0,10),(10,0)],[(0,0),(10,10)]],
"Y":[[(0,10),(5,5),(10,10)],[(5,5),(5,0)]],
"Z":[[(0,10),(10,10),(0,0),(10,0)]]

}


# TEXT → GCODE
def text_to_gcode(text):

    x_offset = 0
    y_offset = 0

    gcode = []

    for char in text.upper():

        # space
        if char == " ":
            x_offset += 15
            continue

        # new line
        if char == "\n":
            y_offset -= 20
            x_offset = 0
            continue

        # ignore punctuation
        if not char.isalpha():
            x_offset += 10
            continue

        if char not in letters:
            x_offset += 15
            continue

        paths = letters[char]

        for stroke in paths:

            start = stroke[0]

            gcode.append(f"G0 X{start[0]+x_offset} Y{start[1]+y_offset}")
            gcode.append("M3")

            for point in stroke[1:]:
                gcode.append(f"G1 X{point[0]+x_offset} Y{point[1]+y_offset}")

            gcode.append("M5")

        x_offset += 15

    return "\n".join(gcode)



@app.route("/save", methods=["POST"])
def save():

    data = request.get_json()

    print("Received request:", data)

    speech = correct_punctuation(data["speech"])

    with open("speech.txt","w",encoding="utf-8") as file:
        file.write(speech + "\n")

    print("Text saved to speech.txt")

    gcode = text_to_gcode(speech)

    with open("gcode.txt","w",encoding="utf-8") as file:
        file.write(gcode)

    print("Gcode generated")

    return jsonify({"status":"saved"})


if __name__ == "__main__":
    app.run(debug=True)