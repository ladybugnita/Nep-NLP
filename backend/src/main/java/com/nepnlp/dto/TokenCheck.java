package com.nepnlp.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

/**
 * One checked token. {@code details} (cost + edit explanation per suggestion) and
 * {@code source} were added with the nepnorm engine; older clients can ignore them.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonInclude(JsonInclude.Include.NON_NULL)
public record TokenCheck(
        String token,
        @JsonProperty("is_correct") boolean isCorrect,
        List<String> suggestions,
        List<Map<String, Object>> details,
        String source
) {}
