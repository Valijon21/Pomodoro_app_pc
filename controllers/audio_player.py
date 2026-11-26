import math
import os
import struct
import wave
import pygame
from config import ASSETS_DIR, DATA_DIR, logger

# Ensure assets directory exists when writable (source mode)
AUDIO_DIR = os.path.join(ASSETS_DIR, 'sounds')
try:
    os.makedirs(AUDIO_DIR, exist_ok=True)
except OSError:
    pass
LOFI_FILE = os.path.join(AUDIO_DIR, "lofi_bg.mp3")
ALARM_FILE = os.path.join(AUDIO_DIR, "alarm.wav")

_alarm_sound = None
_alarm_playing = False

try:
    pygame.mixer.init()
    _mixer_ready = True
except Exception as e:
    logger.warning(f"Pygame mixer ishga tushmadi: {e}")
    _mixer_ready = False


def ensure_alarm_sound(filepath: str = ALARM_FILE) -> str:
    """Generate a classic mechanical twin-bell 'TRRRRING' alarm WAV file if missing."""
    if os.path.exists(filepath):
        return filepath

    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    sample_rate = 44100
    amplitude = 20000
    strike_hz = 26.0  # Hammer strikes per second for classic "trrrring"

    def append_ring(frames_buf: bytearray, ring_dur: float, tail_dur: float):
        # Classic bell partials (inharmonic metallic ratios)
        partials = [
            (1860.0, 0.55),
            (2790.0, 0.30),
            (4150.0, 0.22),
            (5580.0, 0.12),
        ]
        total_dur = ring_dur + tail_dur
        total_samples = int(sample_rate * total_dur)
        ring_samples = int(sample_rate * ring_dur)
        strike_period = sample_rate / strike_hz

        for i in range(total_samples):
            t = i / sample_rate
            if i < ring_samples:
                # Rapid hammer re-excitation + sustained metallic shimmer
                phase_in_strike = (i % strike_period) / strike_period
                hammer_env = 0.45 + 0.55 * math.exp(-4.5 * phase_in_strike)
                fade_in = min(1.0, i / (sample_rate * 0.01))
                env = fade_in * hammer_env
            else:
                # Natural metallic ring-out after hammer stops
                tail_t = (i - ring_samples) / sample_rate
                env = 0.55 * math.exp(-9.0 * tail_t)

            val = sum(w * math.sin(2.0 * math.pi * f * t) for f, w in partials)
            sample = max(-32767, min(32767, int(amplitude * env * val)))
            frames_buf.extend(struct.pack('<h', sample))

    def append_silence(frames_buf: bytearray, dur: float):
        frames_buf.extend(b'\x00\x00' * int(sample_rate * dur))

    frames = bytearray()
    append_ring(frames, ring_dur=0.60, tail_dur=0.18)  # First "TRRRRING!"
    append_silence(frames, 0.12)
    append_ring(frames, ring_dur=0.60, tail_dur=0.22)  # Second "TRRRRING!"
    append_silence(frames, 0.55)

    with wave.open(filepath, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))

    return filepath


def play_lofi(custom_path=None):
    """Play background music. If custom_path is provided, play that file on a loop."""
    if not _mixer_ready:
        return

    music_file = custom_path if custom_path and os.path.exists(custom_path) else LOFI_FILE

    if not os.path.exists(music_file):
        logger.warning(f"Musiqa fayli topilmadi: {music_file}")
        return

    try:
        pygame.mixer.music.load(music_file)
        pygame.mixer.music.set_volume(0.3)
        pygame.mixer.music.play(-1)  # Loop indefinitely
        logger.info(f"Musiqa boshlandi: {os.path.basename(music_file)}")
    except Exception as e:
        logger.error(f"Musiqa ijro etishda xatolik ({music_file}): {e}")


def stop_lofi():
    """Stop the background music."""
    if not _mixer_ready:
        return
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.fadeout(500)
            logger.info("Lo-Fi musiqa to'xtatildi")
    except Exception:
        logger.error("Lo-Fi stop qilishda xatolik", exc_info=True)


def play_alarm(custom_alarm_path=None):
    """Play alarm sound in a loop until stop_alarm() is called."""
    global _alarm_sound, _alarm_playing
    stop_alarm()

    alarm_file = custom_alarm_path if custom_alarm_path and os.path.exists(custom_alarm_path) else ensure_alarm_sound(ALARM_FILE)

    if _mixer_ready:
        try:
            _alarm_sound = pygame.mixer.Sound(alarm_file)
            _alarm_sound.set_volume(0.9)
            _alarm_sound.play(loops=-1)
            _alarm_playing = True
            logger.info(f"Budilnik chalindi: {os.path.basename(alarm_file)}")
            return
        except Exception as e:
            logger.error(f"Budilnik ijro etishda xatolik ({alarm_file}): {e}")

    # Windows fallback if pygame mixer is unavailable
    try:
        import winsound
        winsound.PlaySound(alarm_file, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)
        _alarm_playing = True
    except Exception:
        pass


def stop_alarm():
    """Stop looping alarm sound."""
    global _alarm_sound, _alarm_playing
    if _alarm_sound is not None:
        try:
            _alarm_sound.stop()
        except Exception:
            pass
        _alarm_sound = None

    if _alarm_playing:
        try:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
        _alarm_playing = False
        logger.info("Budilnik to'xtatildi")
