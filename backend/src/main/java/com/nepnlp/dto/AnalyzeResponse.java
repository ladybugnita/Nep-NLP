package com.nepnlp.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;
import java.util.List;
import java.util.Map;

/**
 * /api/analyze result. {@code withoutNormalization} is the same model on the raw input, so the
 * UI can show what normalization changed. {@code recordId} is added by the backend (MongoDB).
 */
@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonInclude(JsonInclude.Include.NON_NULL)
public record AnalyzeResponse(
        String task,
        String original,
        String modelInput,
        NormalizeResponse normalization,
        Prediction prediction,
        Prediction withoutNormalization,
        Boolean changedByNormalization,
        List<ExplanationWord> explanation,
        String explanationMethod,
        List<Highlight> highlights,
        Map<String, Double> timingMs,
        String recordId
) {
    public AnalyzeResponse withRecordId(String id) {
        return new AnalyzeResponse(task, original, modelInput, normalization, prediction,
                withoutNormalization, changedByNormalization, explanation, explanationMethod,
                highlights, timingMs, id);
    }
}
