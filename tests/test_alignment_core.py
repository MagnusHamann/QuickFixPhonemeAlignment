"""Core tests for QuickFixPhonemeAlignment."""

from __future__ import annotations

import tempfile
import unittest
import wave
from pathlib import Path

from align.draft_aligner import DraftAlignmentEngine
from align.mfa_dependencies import _looks_like_acoustic_model
from align.targeting import apply_alignment_scope, normalize_phone_symbol
from align.textgrid_parser import parse_mfa_textgrid
from alignment.models import AlignmentOptions, validate_intervals
from exporters.bundle import write_alignment_bundle
from exporters.textgrid import write_textgrid
from ingest.file_utils import discover_corpus, output_directory_for, unique_output_path
from ingest.transcripts import read_transcript, tokenize_transcript
from lexicon.pronunciation import PronunciationResolver, guess_pronunciation, load_pronunciation_dictionary
from transcribe.model_setup import sha1_file


class DummyRunner:
    ready = False


class IngestTests(unittest.TestCase):
    def test_discovery_groups_same_stem_audio_and_transcript(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audio = root / "sample.wav"
            transcript = root / "sample.txt"
            lexicon = root / "english.dict"
            ignored_dir = root / "QuickFixPhonemeAlignment"
            ignored_dir.mkdir()
            ignored = ignored_dir / "sample_2.wav"
            audio.write_bytes(b"audio")
            transcript.write_text("hello world", encoding="utf-8")
            lexicon.write_text("HELLO HH AH L OW\n", encoding="utf-8")
            ignored.write_bytes(b"generated")

            discovery = discover_corpus([root])

            alignable = [item for item in discovery.items if item.can_align]
            self.assertEqual(len(alignable), 1)
            self.assertEqual(alignable[0].audio_path, audio)
            self.assertEqual(alignable[0].transcript_path, transcript)
            self.assertEqual(discovery.lexicon_paths, [lexicon])

    def test_output_paths_are_inside_alignment_folder_and_unique(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "recording.wav"
            source.write_bytes(b"audio")
            first = unique_output_path(source, "alignment", ".json")
            self.assertEqual(output_directory_for(source), Path(folder) / "QuickFixPhonemeAlignment")
            first.write_text("existing", encoding="utf-8")
            second = unique_output_path(source, "alignment", ".json")
            self.assertEqual(second.name, "recording_alignment_2.json")


class TranscriptTests(unittest.TestCase):
    def test_tokenize_normalizes_numbers_and_apostrophes(self) -> None:
        tokens = tokenize_transcript("It's 2 quick-fix tests.", lowercase=True)
        self.assertEqual([token.text for token in tokens], ["its", "two", "quick", "fix", "tests"])
        self.assertIn("apostrophe_removed", tokens[0].flags)
        self.assertIn("number_normalized", tokens[1].flags)
        self.assertIn("sentence_initial", tokens[0].positions)
        self.assertIn("sentence_medial", tokens[2].positions)
        self.assertIn("sentence_final", tokens[-1].positions)

    def test_json_and_textgrid_transcripts_are_read(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            json_path = root / "sample.json"
            textgrid_path = root / "sample.TextGrid"
            json_path.write_text('{"segments": [{"text": "hello"}, {"text": "world"}]}', encoding="utf-8")
            textgrid_path.write_text('text = "hello"\ntext = ""\ntext = "world"\n', encoding="utf-8")
            self.assertEqual(read_transcript(json_path), "hello world")
            self.assertEqual(read_transcript(textgrid_path), "hello world")


class LexiconTests(unittest.TestCase):
    def test_dictionary_and_g2p_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            dictionary = Path(folder) / "lex.dict"
            dictionary.write_text("HELLO HH AH L OW\n", encoding="utf-8")
            entries = load_pronunciation_dictionary(dictionary)
            self.assertEqual(entries["hello"], ["HH", "AH", "L", "OW"])

            tokens = tokenize_transcript("hello zebra", lowercase=True)
            resolved = PronunciationResolver(dictionary, use_g2p=True).resolve(tokens)
            self.assertEqual(resolved[0].source, "dictionary")
            self.assertEqual(resolved[1].source, "g2p")
            self.assertTrue(guess_pronunciation("phone"))


class AlignmentTests(unittest.TestCase):
    def test_draft_alignment_returns_nested_monotonic_intervals(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audio = root / "sample.wav"
            transcript = root / "sample.txt"
            _write_silent_wav(audio, seconds=1.0)
            transcript.write_text("hello world", encoding="utf-8")

            tokens = tokenize_transcript(transcript.read_text(encoding="utf-8"))
            pronunciations = PronunciationResolver(use_g2p=True).resolve(tokens)
            result = DraftAlignmentEngine().align(audio, transcript, pronunciations, DummyRunner())

            self.assertEqual(result.duration_ms, 1000)
            self.assertEqual([word.text for word in result.words], ["hello", "world"])
            self.assertGreater(result.phone_count, 0)
            self.assertEqual(validate_intervals(result), [])
            self.assertEqual(result.words[0].phones[0].start_ms, result.words[0].start_ms)

    def test_specific_word_scope_filters_review_result(self) -> None:
        result = _align_text("hello world. hello again")
        scoped = apply_alignment_scope(
            result,
            AlignmentOptions(alignment_mode="specific_word", target_word="hello"),
        )
        self.assertEqual([word.text for word in scoped.words], ["hello", "hello"])
        self.assertIn("scope:specific_word", scoped.flags)

    def test_phoneme_scope_keeps_words_but_limits_phone_tier(self) -> None:
        result = _align_text("quick hello test. hello again")
        scoped = apply_alignment_scope(
            result,
            AlignmentOptions(
                alignment_mode="phonemes_in_words",
                target_word="hello",
                position_filter="sentence_medial",
            ),
        )
        self.assertEqual([word.text for word in scoped.words], ["quick", "hello", "test", "hello", "again"])
        self.assertEqual(len(scoped.words[1].phones), 4)
        self.assertEqual(scoped.words[0].phones, [])
        self.assertEqual(scoped.words[3].phones, [])
        self.assertIn("phones_out_of_scope", scoped.words[3].flags)

    def test_following_phoneme_accepts_keyboard_and_ipa_aliases(self) -> None:
        self.assertEqual(normalize_phone_symbol("/ŋ/"), "NG")
        self.assertEqual(normalize_phone_symbol("sh"), "SH")

        result = _align_text("hello world")
        scoped = apply_alignment_scope(
            result,
            AlignmentOptions(alignment_mode="phonemes_in_words", following_phoneme="ow"),
        )
        self.assertEqual(scoped.words[0].phones, [])
        self.assertGreater(len(scoped.words[1].phones), 0)

    def test_export_bundle_writes_selected_formats(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audio = root / "sample.wav"
            transcript = root / "sample.txt"
            _write_silent_wav(audio, seconds=0.5)
            transcript.write_text("hello", encoding="utf-8")
            tokens = tokenize_transcript("hello")
            pronunciations = PronunciationResolver(use_g2p=True).resolve(tokens)
            result = DraftAlignmentEngine().align(audio, transcript, pronunciations, DummyRunner())

            created = write_alignment_bundle(result, AlignmentOptions(export_csv=False))
            self.assertEqual(len(created), 3)
            self.assertTrue(any(path.suffix == ".TextGrid" for path in created))
            for path in created:
                self.assertTrue(path.exists())

            textgrid = root / "manual.TextGrid"
            write_textgrid(textgrid, result)
            content = textgrid.read_text(encoding="utf-8")
            self.assertIn('name = "words"', content)
            self.assertIn('name = "phones"', content)


class PresetTests(unittest.TestCase):
    def test_whisper_model_checksum_helper(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "model.bin"
            path.write_bytes(b"quickfix")
            self.assertEqual(sha1_file(path), "6402742ac9f5e0dd0511628723960deac84da916")

    def test_mfa_acoustic_model_detection_accepts_zip_and_model_folder(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "english_mfa.zip"
            archive.write_bytes(b"zip")
            model_dir = root / "english_mfa"
            model_dir.mkdir()
            (model_dir / "meta.yaml").write_text("name: english_mfa", encoding="utf-8")
            self.assertTrue(_looks_like_acoustic_model(archive))
            self.assertTrue(_looks_like_acoustic_model(model_dir))

    def test_mfa_textgrid_parser_nests_phones_in_words(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audio = root / "sample.wav"
            transcript = root / "sample.lab"
            textgrid = root / "sample.TextGrid"
            _write_silent_wav(audio, seconds=1.0)
            transcript.write_text("hello", encoding="utf-8")
            textgrid.write_text(
                "\n".join(
                    [
                        'File type = "ooTextFile"',
                        'Object class = "TextGrid"',
                        "item [1]:",
                        '    class = "IntervalTier"',
                        '    name = "words"',
                        "    intervals [1]:",
                        "        xmin = 0",
                        "        xmax = 0.5",
                        '        text = "hello"',
                        "item [2]:",
                        '    class = "IntervalTier"',
                        '    name = "phones"',
                        "    intervals [1]:",
                        "        xmin = 0",
                        "        xmax = 0.2",
                        '        text = "HH"',
                        "    intervals [2]:",
                        "        xmin = 0.2",
                        "        xmax = 0.5",
                        '        text = "AH"',
                    ]
                ),
                encoding="utf-8",
            )

            result = parse_mfa_textgrid(textgrid, audio, transcript, "sample")

            self.assertEqual(result.flags, ["mfa_alignment_engine"])
            self.assertEqual(result.words[0].text, "hello")
            self.assertEqual([phone.symbol for phone in result.words[0].phones], ["HH", "AH"])


def _write_silent_wav(path: Path, seconds: float) -> None:
    rate = 16000
    frames = int(rate * seconds)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(b"\x00\x00" * frames)


def _align_text(text: str):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        audio = root / "sample.wav"
        transcript = root / "sample.txt"
        _write_silent_wav(audio, seconds=2.0)
        transcript.write_text(text, encoding="utf-8")
        tokens = tokenize_transcript(text)
        pronunciations = PronunciationResolver(use_g2p=True).resolve(tokens)
        result = DraftAlignmentEngine().align(audio, transcript, pronunciations, DummyRunner())
        return result


if __name__ == "__main__":
    unittest.main()
