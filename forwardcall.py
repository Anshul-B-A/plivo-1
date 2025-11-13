from flask import Flask, request, Response
from plivo import plivoxml

app = Flask(__name__)

# Public MP3
AUDIO_URL = "https://s3.amazonaws.com/static.plivo.com/rock.mp3"
ASSOCIATE_NUMBER = "+15551234567"   

@app.route("/ivr_language", methods=['GET','POST'])
def ivr_language():
    resp = plivoxml.ResponseElement()
    getdig = plivoxml.GetDigitsElement(action="https://yourdomain/ivr_level2", method="POST", timeout=7, numDigits=1, retries=1)
    getdig.add(plivoxml.SpeakElement("Please select a language. Press 1 for English. Press 2 for Spanish."))
    resp.add(getdig)
    # fallback
    resp.add(plivoxml.SpeakElement("We did not receive any input. Redirecting to language selection."))
    resp.add(plivoxml.RedirectElement("https://yourdomain/ivr_language"))
    return Response(resp.to_string(), mimetype='application/xml')

@app.route("/ivr_level2", methods=['POST'])
def ivr_level2():
    digit = request.values.get('Digits')  # Plivo sends 'Digits'
    # Choose language
    if digit == '1':
        # English level 2
        resp = plivoxml.ResponseElement()
        getdig = plivoxml.GetDigitsElement(action="https://yourdomain/ivr_action_english", method="POST", timeout=7, numDigits=1, retries=1)
        getdig.add(plivoxml.SpeakElement("English menu. Press 1 to hear a short message. Press 2 to connect to an associate."))
        resp.add(getdig)
        resp.add(plivoxml.SpeakElement("No input received. Returning to language selection."))
        resp.add(plivoxml.RedirectElement("https://yourdomain/ivr_language"))
        return Response(resp.to_string(), mimetype='application/xml')

    elif digit == '2':
        # Spanish level 2
        resp = plivoxml.ResponseElement()
        getdig = plivoxml.GetDigitsElement(action="https://yourdomain/ivr_action_spanish", method="POST", timeout=7, numDigits=1, retries=1)
        getdig.add(plivoxml.SpeakElement("Menú en español. Presione 1 para escuchar un mensaje corto. Presione 2 para comunicarse con un asociado."))
        resp.add(getdig)
        resp.add(plivoxml.SpeakElement("No input. Volviendo a selección de idioma."))
        resp.add(plivoxml.RedirectElement("https://yourdomain/ivr_language"))
        return Response(resp.to_string(), mimetype='application/xml')

    else:
        # invalid input — repeat language choice
        resp = plivoxml.ResponseElement()
        resp.add(plivoxml.SpeakElement("Invalid input."))
        resp.add(plivoxml.RedirectElement("https://yourdomain/ivr_language"))
        return Response(resp.to_string(), mimetype='application/xml')

@app.route("/ivr_action_english", methods=['POST'])
def ivr_action_english():
    digit = request.values.get('Digits')
    resp = plivoxml.ResponseElement()
    if digit == '1':
        resp.add(plivoxml.PlayElement(AUDIO_URL))
        resp.add(plivoxml.SpeakElement("Thank you. Goodbye."))
    elif digit == '2':
        dial = plivoxml.DialElement()
        dial.add(plivoxml.NumberElement(ASSOCIATE_NUMBER))
        resp.add(dial)
    else:
        resp.add(plivoxml.SpeakElement("Invalid input. Returning to language selection."))
        resp.add(plivoxml.RedirectElement("https://yourdomain/ivr_language"))
    return Response(resp.to_string(), mimetype='application/xml')

@app.route("/ivr_action_spanish", methods=['POST'])
def ivr_action_spanish():
    digit = request.values.get('Digits')
    resp = plivoxml.ResponseElement()
    if digit == '1':
        resp.add(plivoxml.PlayElement(AUDIO_URL))
        resp.add(plivoxml.SpeakElement("Gracias. Adiós."))
    elif digit == '2':
        dial = plivoxml.DialElement()
        dial.add(plivoxml.NumberElement(ASSOCIATE_NUMBER))
        resp.add(dial)
    else:
        resp.add(plivoxml.SpeakElement("Entrada inválida. Regresando a selección de idioma."))
        resp.add(plivoxml.RedirectElement("https://yourdomain/ivr_language"))
    return Response(resp.to_string(), mimetype='application/xml')

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
