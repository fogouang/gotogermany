/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Une étape de l'Aufgabe, dans l'ordre de l'examen.
 *
 * type : instructions_audio | prep | stimulus_audio | prompt_audio | speak
 * - prep / speak : `seconds` imposées ;
 * - audios : `audio_path` (mp3 importé, servi sous /audio) ou, à défaut,
 * `audio_urls` (voix edge-tts générées par le serveur, jouées à la suite).
 * `show` : support affiché à partir de cette étape (stimulus_text, grafik, gliederung).
 */
export type TestDafPhaseOut = {
    type: string;
    seconds?: (number | null);
    show?: (string | null);
    audio_path?: (string | null);
    audio_urls?: Array<string>;
    duration_seconds?: (number | null);
};

