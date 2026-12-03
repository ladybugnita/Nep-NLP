package com.nepnlp.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;

/** Run the nepnorm pipeline; {@code disable} lists steps to skip (ablation / debugging). */
@JsonInclude(JsonInclude.Include.NON_NULL)
public record NormalizeRequest(
        @NotBlank(message = "text must not be blank")
        @Size(max = 20000, message = "text too long")
        String text,
        List<@Pattern(regexp = "unicode|legacy|detect|transliterate|spell",
                message = "unknown pipeline step") String> disable
) {}
