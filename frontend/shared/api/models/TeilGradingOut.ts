/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CriterionScoreOut } from './CriterionScoreOut';
export type TeilGradingOut = {
    teil_number: number;
    teil_name: string;
    criteria: Array<CriterionScoreOut>;
    teil_score: number;
    teil_max_score: number;
    loesungshinweise?: (string | null);
    modellantwort?: (Record<string, any> | null);
};

