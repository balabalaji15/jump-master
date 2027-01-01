"""Speech-to-text spelling correction (freefall/audio/utterance.py).

Fixes common dictation splits/homophones for app and developer terms while
leaving Tanglish and ordinary prose untouched.
"""

from freefall.audio.utterance import correct_speech_spelling


def test_corrects_app_and_dev_terms():
    assert correct_speech_spelling("sky fall") == "Skyfall"
    assert correct_speech_spelling("git hub") == "GitHub"
    assert correct_speech_spelling("v s s code") == "VS Code"
    assert correct_speech_spelling("pie thon") == "Python"
    assert correct_speech_spelling("type script") == "TypeScript"
    assert correct_speech_spelling("java script") == "JavaScript"
    assert correct_speech_spelling("power shell") == "PowerShell"
    assert correct_speech_spelling("open a i") == "OpenAI"
    assert correct_speech_spelling("chat g p t") == "ChatGPT"


def test_docker_postgres_fastapi():
    assert correct_speech_spelling("doc ker") == "Docker"
    assert correct_speech_spelling("post gres") == "Postgres"
    assert correct_speech_spelling("fast api") == "FastAPI"


def test_preserves_tanglish_and_ordinary_prose():
    # Tanglish and normal sentences: no app/dev term present, nothing changes.
    assert correct_speech_spelling("enga illa work pannitu") == "enga illa work pannitu"
    assert correct_speech_spelling("naan sonna mattum sei") == "naan sonna mattum sei"
    assert correct_speech_spelling("open the file and save it") == "open the file and save it"
    # Words that contain a correction as a substring are left alone.
    assert correct_speech_spelling("skylight") == "skylight"
    assert correct_speech_spelling("githubber") == "githubber"


def test_empty_and_noise_only():
    assert correct_speech_spelling("") == ""
    assert correct_speech_spelling("   ") == ""
    assert correct_speech_spelling("[BLANK_AUDIO]") == ""


def test_multiple_corrections_in_one_utterance():
    assert correct_speech_spelling("sky fall git hub open a i") == (
        "Skyfall GitHub OpenAI"
    )
