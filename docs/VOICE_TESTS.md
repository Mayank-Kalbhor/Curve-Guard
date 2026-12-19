# CurveGuard test calls

Only use your own private phones or consenting test recipients. The roles represent police and hospital desks in a drill. Never enter emergency dispatch, real hospital, police or public service lines. The detector has false positives and misses. Use this feature for a supervised exercise on a trusted local machine.

## Local voice preview

Open Collision Prevention → Collision despite warning → Test phone setup or AI Video Analysis → Accident Detection → Test phone setup. Enter a spoken landmark, the two personal numbers in international format starting with + and a language. Confirm consent and save. Preview voice on this device uses browser speech synthesis. Installed voices may differ from the phone voice. No provider account is required for preview.

The test location is supplied by the operator. It is independent of the recorded clip. Add decimal latitude and longitude if desired. Multiple contacts per role require site and contact coordinates. The closest phone in each group is selected by straight-line distance. The saved summary shows the selected last four digits. Each role requires a different phone.

## Connecting real test phones

1. Obtain a voice-enabled Twilio number with outbound permissions for the intended countries. Check account restrictions, destination availability and charges. Both recipients must agree to automated test calls and be registered as [verified caller IDs](https://www.twilio.com/docs/voice/api/outgoing-caller-ids) in that account. CurveGuard checks that list. It does not start phone verification.
2. For setup without restarting, save contacts and use **Connect Twilio** in the same panel. Enter the Account SID, Auth Token and caller number on the trusted loopback page only. Credentials stay in server memory. Use **Check test phones without calling** to verify the recipients. For collision playback, enable calls at the beginning and select **Play with calls**. The simulated impact at 15.4 seconds triggers a drill message. Reset or seeking disarms calls.
3. Alternatively, stop the existing local server and client using the exact stop commands printed by their launcher. In PowerShell, run the following from the repository.

       .\start_voice.ps1

4. Enter the Twilio Account SID, voice-enabled caller number in international format and Auth Token at the local prompts. The token prompt is hidden. Keep these secrets out of chat and Git. The backend reads TWILIO_ACCOUNT_SID, TWILIO_FROM_NUMBER and TWILIO_AUTH_TOKEN from its process environment. Restart without these variables to disable calling. Run a single local backend worker.
5. Open the test phone setup, check recipients and location, then select the checkbox for this analysis. Click **Analyse and call test phones**. This authorizes actual calls for the first qualifying event in this run. There is no second confirmation after detection. Cancellation after submission cannot retract calls.
6. Review test call history on the Emergency SOS page. Twilio [Calls](https://www.twilio.com/docs/voice/api/call-resource) receive inline [TwiML speech](https://www.twilio.com/docs/voice/twiml/say/text-speech) in English or Hindi. The message identifies the drill, reports a possible collision and recording time, states the supplied test location, says injuries are unknown and requests no response. No images or footage are sent to Twilio.

Only explicitly enabled recorded detector runs and the Collision despite warning exercise can dial. Sensor reports, prevention runs, motion analysis, previews and recorded video playback do not dial. The mock incident record remains local. Separate test call history tracks the real provider requests. One pair per run and a ten-minute global cooldown limit duplicates. Do not retry uncertain submissions until you check the provider log. A completed call does not prove somebody heard it. Provider status is refreshed when viewing the history. If credentials or verification fail, disable calls to continue in local simulation.

Saved contact numbers, exercise coordinates and consent are kept in the local SQLite database under .runtime. Clear saved contacts removes the current settings. Earlier call records retain the spoken message, masked number, timestamp, provider identifier and incident link. Keep the computer and database private. Provider records are governed by your account.

## Verification

    .\.venv\Scripts\python.exe -m unittest discover -s tests -p test_voice.py -v
    node frontend/check-voice.mjs

The Edge test uses disposable form fixtures. The Python integration test uses a temporary database, the real detector when installed, and mocked provider requests. No paid calls are made by the tests.
