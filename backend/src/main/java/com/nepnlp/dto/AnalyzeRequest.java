package com.nepnlp.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;

/**
 * Normalize -> classify -> explain. Null fields are omitted when forwarded, so the ML
 * service defaults apply (task=sentiment, normalize=true, explain=true).
 */
@JsonInclude(JsonInclude.Include.NON_NULL)
public record AnalyzeRequest(
        @NotBlank(message = "text must not be blank")
        @Size(max = 20000, message = "text too long")
        String text,
        @Pattern(regexp = "sentiment|news", message = "task must be 'sentiment' or 'news'")
        String task,
        Boolean normalize,
        Boolean explain,
        List<@Pattern(regexp = "unicode|legacy|detect|transliterate|spell",
                message = "unknown pipeline step") String> disable
) {}
