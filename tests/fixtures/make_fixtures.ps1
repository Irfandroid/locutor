# Regenerate local-only test audio (Windows SAPI voices).
# Tests run without these; they are for manual end-to-end runs.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$text = "Hi everyone, this is a short recording for the transcription test. " +
  "Today we deploy the new API gateway to Kubernetes, check the meeting notes, " +
  "and review the sprint backlog. The conference track starts at ten, and the " +
  "keynote is about data pipelines. Speaker two will cover observability, " +
  "logging, and the migration plan for the transcript service. Thanks for " +
  "listening, see you in the next session."

Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SetOutputToWaveFile((Join-Path $PSScriptRoot "speech.wav"))
$synth.Speak($text)
$synth.Dispose()

@'
import wave
from pathlib import Path

base = Path(__file__).parent / "speech.wav"
src = wave.open(str(base))
rate = src.getframerate()
data = src.readframes(src.getnframes())
src.close()
pause = b"\x00\x00" * int(rate * 0.4)
out = wave.open(str(Path(__file__).parent / "long.wav"), "wb")
out.setnchannels(1)
out.setsampwidth(2)
out.setframerate(rate)
for _ in range(12):
    out.writeframes(data)
    out.writeframes(pause)
out.close()
print("long.wav written")
'@ | ..\.venv\Scripts\python.exe -
