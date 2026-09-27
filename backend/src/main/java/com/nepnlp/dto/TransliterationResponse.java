package com.nepnlp.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

/** Romanized Nepali -> Devanagari result (code-mix aware: English words kept as typed). */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonInclude(JsonInclude.Include.NON_NULL)
public record TransliterationResponse(
        String input,
        String output,
        String engine,
        List<Map<String, Object>> changes,
        @JsonProperty("kept_english") Integer keptEnglish
) {}
