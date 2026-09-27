package com.nepnlp.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;
import java.util.List;

/**
 * A classifier prediction with an explicit "uncertain" state. {@code calibrated} is false
 * until the confidence scores have been checked (ECE) on held-out data.
 */
@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonInclude(JsonInclude.Include.NON_NULL)
public record Prediction(
        String label,
        double confidence,
        List<LabelScore> scores,
        String model,
        boolean uncertain,
        String uncertainReason,
        boolean calibrated
) {}
