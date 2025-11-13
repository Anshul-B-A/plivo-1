import os
import plivo
from flask import Flask, jsonify
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)

@app.route('/make_call', methods=['GET'])
def make_call():
    client = plivo.RestClient(os.getenv("PLIVO_AUTH_ID"), os.getenv("PLIVO_AUTH_TOKEN"))
    response = client.calls.create(
        from_=os.getenv("CALLER_ID"),
        to_=os.getenv("DESTINATION_NUMBER"),
        answer_url=os.getenv("ANSWER_URL"),
        answer_method='POST'
    )
    return jsonify(response)
