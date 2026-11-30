/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { TestDafPhaseOut } from './TestDafPhaseOut';
export type TestDafTaskOut = {
    teil_number: number;
    name: string;
    title?: (string | null);
    situation?: (string | null);
    instructions?: (string | null);
    prep_seconds: number;
    speak_seconds: number;
    max_score: number;
    stimulus_text?: (string | null);
    stimulus_hidden_after_seconds?: (number | null);
    grafik?: (Record<string, any> | null);
    gliederung?: (Array<string> | null);
    gliederung_title?: (string | null);
    context_image?: (string | null);
    phases?: Array<TestDafPhaseOut>;
    interlocutor?: (string | null);
};

