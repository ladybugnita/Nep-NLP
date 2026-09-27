package com.nepnlp.controller;

import static org.hamcrest.Matchers.containsString;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.nepnlp.dto.AnalyzeResponse;
import com.nepnlp.dto.LabelScore;
import com.nepnlp.dto.Prediction;
import com.nepnlp.service.NlpService;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.client.ResourceAccessException;

@WebMvcTest(NlpController.class)
class NlpControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    NlpService service;

    private static AnalyzeResponse sample() {
        Prediction p = new Prediction("तटस्थ", 0.4, List.of(new LabelScore("तटस्थ", 0.4)),
                "baseline", true, "confidence 0.40 < 0.50", false);
        return new AnalyzeResponse("sentiment", "k xa", "के छ", null, p, p, false, List.of(),
                "occlusion", List.of(), Map.of("total", 1.0), "rec-1");
    }

    @Test
    void analyzeReturnsSnakeCaseJsonWithUncertainState() throws Exception {
        when(service.analyze(any())).thenReturn(sample());

        mvc.perform(post("/api/analyze").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"text\":\"k xa\",\"task\":\"sentiment\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.model_input").value("के छ"))
                .andExpect(jsonPath("$.prediction.uncertain").value(true))
                .andExpect(jsonPath("$.prediction.uncertain_reason").value("confidence 0.40 < 0.50"))
                .andExpect(jsonPath("$.prediction.calibrated").value(false))
                .andExpect(jsonPath("$.record_id").value("rec-1"))
                .andExpect(jsonPath("$.normalization").doesNotExist());
    }

    @Test
    void analyzeRejectsUnknownTaskBlankTextAndUnknownStep() throws Exception {
        for (String body : List.of(
                "{\"text\":\"x\",\"task\":\"weather\"}",
                "{\"text\":\"   \"}",
                "{\"text\":\"x\",\"disable\":[\"bogus\"]}")) {
            mvc.perform(post("/api/analyze").contentType(MediaType.APPLICATION_JSON).content(body))
                    .andExpect(status().isBadRequest());
        }
        verify(service, never()).analyze(any());
    }

    @Test
    void normalizeValidatesSteps() throws Exception {
        mvc.perform(post("/api/normalize").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"text\":\"x\",\"disable\":[\"spelling\"]}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void mlServiceDownGives503WithClearMessage() throws Exception {
        when(service.analyze(any())).thenThrow(new ResourceAccessException("connection refused"));

        mvc.perform(post("/api/analyze").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"text\":\"x\"}"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.message").value(containsString("ML service")));
    }
}
