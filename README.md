Plivo IVR Demo 
----------------------------------------------------

What this does:
- Initiates an outbound call via Plivo to a given phone number.
- Presents a 2-level IVR:
  Level 1: Language (1 English, 2 Spanish)
  Level 2: (for chosen language) Press 1 to play audio file, Press 2 to forward to associate live.

Files:
- app.py : Flask application with Plivo integration and IVR XML
- templates/index.html : Small web UI to trigger calls
- requirements.txt : Python deps

Setup:
1. clone repo
2. create virtualenv, activate it
   python3 -m venv venv
   source venv/bin/activate
3. pip install -r requirements.txt
4. copy .env file and set PLIVO_AUTH_ID, PLIVO_AUTH_TOKEN, FROM_NUMBER (a Plivo number or verified caller ID)
   Also set ASSOCIATE_NUMBER to the number you want to forward to (placeholder ok).
5. run:
   flask run --host=0.0.0.0 --port=5000

Expose locally (for Plivo webhooks):
- Plivo needs a public URL for the answer_url. Use ngrok:
   ngrok http 5000
  Note the https URL

- In the code we set answer_url dynamically to request.url_root + "answer".
  If you run locally and use the included UI it will create the call with the correct answer_url.
  Alternatively trigger via curl from any host:
   curl -X POST -F "to_number=+91xxxxxxxxxx" 
Testing:
- Click the UI or run the curl. Answer the phone.
- Follow prompts:
  - Press 1 for English or 2 for Spanish
  - Press 1 to hear the Trumpet.mp3
  - Press 2 to forward the call to ASSOCIATE_NUMBER

Notes / improvements:
- Add logging for call UUIDs and Plivo webhook payloads to debug.
- You can replace the PlayElement URL with any public MP3.
- Optionally add call recording, better retry/backoff logic, or use Plivo's PHLO for a drag-and-drop flow.

Security:
- Keep PLIVO_AUTH_TOKEN secret.
- If deploying publicly, use HTTPS and validate inbound webhook source if needed.



import os
from flask import Flask, request, Response, render_template, redirect, url_for
import plivo
from plivo import plivoxml

app = Flask(__name__)

# Config (environment variables)
PLIVO_AUTH_ID = os.environ.get("PLIVO_AUTH_ID", "")
PLIVO_AUTH_TOKEN = os.environ.get("PLIVO_AUTH_TOKEN", "")
FROM_NUMBER = os.environ.get("FROM_NUMBER", "")  # your Plivo/verified caller ID
ASSOCIATE_NUMBER = os.environ.get("ASSOCIATE_NUMBER", "+15551234567")  # placeholder, change to test number
TRUMPET_URL = os.environ.get("TRUMPET_URL", "https://s3.amazonaws.com/plivocloud/Trumpet.mp3")

# Retry / attempt params
MAX_RETRIES = 2  # how many times to repeat on invalid input


# --- WEB UI (optional) ---
@app.route("/")
def index():
    return render_template("index.html", from_number=FROM_NUMBER)


@app.route("/call", methods=["POST"])
def call():
    """
    Trigger outbound call using Plivo SDK.
    The call will hit /answer as the answer_url to start IVR flow.
    """
    to_number = request.form.get("to_number") or request.form.get("to")
    if not to_number:
        return "Please provide a phone number (to)", 400

    client = plivo.RestClient(auth_id=PLIVO_AUTH_ID, auth_token=PLIVO_AUTH_TOKEN)
    try:
        resp = client.calls.create(
            from_=FROM_NUMBER,
            to_=to_number,
            answer_url=request.url_root + "answer",  # Plivo will request this to get XML
            answer_method="GET"
        )
        return redirect(url_for("status", call_uuid=resp["request_uuid"]))
    except Exception as e:
        return f"Error creating call: {e}", 500


@app.route("/status")
def status():
    call_uuid = request.args.get("call_uuid")
    return f"Call triggered. Plivo request UUID: {call_uuid}"


# --- IVR ENTRY POINT FOR ANSWER_URL ---
@app.route("/answer", methods=["GET", "POST"])
def answer():
    """
    When the call connects, Plivo requests this endpoint.
    This returns XML that prompts for language selection (Level 1).
    We'll use <GetDigits> to collect 1 digit and submit to /lang_selected
    """
    response = plivoxml.ResponseElement()

    get_digits = plivoxml.GetDigitsElement(
        action=request.url_root + "lang_selected",
        method="GET",
        timeout=7,
        num_digits=1,
        retries=0  # we'll implement our own retry logic server-side
    )

    # English prompt (and Spanish mention)
    speak_text = ("For English, press 1. Para Español, presione 2.")
    get_digits.add(
        plivoxml.SpeakElement(speak_text)
    )

    response.add(get_digits)
    # if no input, play message and hang up
    response.add(plivoxml.SpeakElement("No input received. Goodbye."))
    return Response(response.to_string(), mimetype="text/xml")


# --- LANGUAGE SELECTED (Level 1 handler) ---
@app.route("/lang_selected", methods=["GET", "POST"])
def lang_selected():
    digit = request.values.get("Digits")
    # attempt count tracking (optional) - Plivo doesn't send attempt count automatically via query param
    attempts = int(request.values.get("attempts", "0"))

    # Validate
    if digit not in ("1", "2"):
        attempts += 1
        if attempts > MAX_RETRIES:
            resp = plivoxml.ResponseElement()
            resp.add(plivoxml.SpeakElement("Too many invalid entries. Goodbye."))
            return Response(resp.to_string(), mimetype="text/xml")
        # repeat language menu
        resp = plivoxml.ResponseElement()
        get_digits = plivoxml.GetDigitsElement(
            action=request.url_root + "lang_selected?attempts=%d" % attempts,
            method="GET",
            timeout=7,
            num_digits=1
        )
        get_digits.add(plivoxml.SpeakElement("Invalid input. For English press 1. Para Español presione 2."))
        resp.add(get_digits)
        resp.add(plivoxml.SpeakElement("No input received. Goodbye."))
        return Response(resp.to_string(), mimetype="text/xml")

    # Map language
    language = "en" if digit == "1" else "es"

    # Now show level 2 menu (action) in selected language
    resp = plivoxml.ResponseElement()
    # set action endpoint to /action_selected with language param
    get_digits2 = plivoxml.GetDigitsElement(
        action=request.url_root + ("action_selected?lang=%s" % language),
        method="GET",
        timeout=7,
        num_digits=1
    )

    if language == "en":
        prompt = "Press 1 to play a short audio message. Press 2 to connect to a live associate."
    else:
        prompt = "Presione 1 para reproducir un breve mensaje de audio. Presione 2 para conectarse con un asociado."

    get_digits2.add(plivoxml.SpeakElement(prompt))
    resp.add(get_digits2)
    resp.add(plivoxml.SpeakElement("No input received. Goodbye."))
    return Response(resp.to_string(), mimetype="text/xml")


# --- ACTION SELECTED (Level 2 handler) ---
@app.route("/action_selected", methods=["GET", "POST"])
def action_selected():
    digit = request.values.get("Digits")
    lang = request.args.get("lang", "en")
    attempts = int(request.values.get("attempts", "0"))

    if digit not in ("1", "2"):
        attempts += 1
        if attempts > MAX_RETRIES:
            resp = plivoxml.ResponseElement()
            resp.add(plivoxml.SpeakElement("Too many invalid entries. Goodbye."))
            return Response(resp.to_string(), mimetype="text/xml")
        # repeat level 2
        resp = plivoxml.ResponseElement()
        get_digits2 = plivoxml.GetDigitsElement(
            action=request.url_root + f"action_selected?lang={lang}&attempts={attempts}",
            method="GET",
            timeout=7,
            num_digits=1
        )
        reprompt = "Invalid choice. Press 1 to play audio. Press 2 to connect to an associate." if lang == "en" else "Opción inválida. Presione 1 para reproducir audio. Presione 2 para conectarse con un asociado."
        get_digits2.add(plivoxml.SpeakElement(reprompt))
        resp.add(get_digits2)
        resp.add(plivoxml.SpeakElement("No input received. Goodbye."))
        return Response(resp.to_string(), mimetype="text/xml")

    resp = plivoxml.ResponseElement()

    if digit == "1":
        # Play audio file (public MP3)
        if lang == "en":
            resp.add(plivoxml.SpeakElement("Playing the message now."))
        else:
            resp.add(plivoxml.SpeakElement("Reproduciendo el mensaje ahora."))
        resp.add(plivoxml.PlayElement(TRUMPET_URL))
        resp.add(plivoxml.SpeakElement("Thank you. Goodbye."))
        return Response(resp.to_string(), mimetype="text/xml")
    else:
        # Dial out to associate / forward the call
        # Using Dial -> Number so the current call will be bridged to associate
        dial = plivoxml.DialElement()
        dial.add(plivoxml.NumberElement(ASSOCIATE_NUMBER))
        resp.add(plivoxml.SpeakElement("Connecting you to an associate now."))
        resp.add(dial)
        # after the dial returns, optional goodbye
        resp.add(plivoxml.SpeakElement("If the call ends, goodbye."))
        return Response(resp.to_string(), mimetype="text/xml")


# --- Health / debug endpoint ---
@app.route("/ping")
def ping():
    return "pong"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
