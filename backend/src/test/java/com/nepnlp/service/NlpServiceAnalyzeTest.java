package com.nepnlp.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.nepnlp.client.MlServiceClient;
import com.nepnlp.dto.AnalyzeRequest;
import com.nepnlp.dto.AnalyzeResponse;
import com.nepnlp.dto.LabelScore;
import com.nepnlp.dto.Prediction;
import com.nepnlp.model.AnalysisRecord;
import com.nepnlp.repository.AnalysisRecordRepository;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class NlpServiceAnalyzeTest {

    private final MlServiceClient ml = mock(MlServiceClient.class);
    private final AnalysisRecordRepository repo = mock(AnalysisRecordRepository.class);
    private final NlpService service = new NlpService(ml, repo, new ObjectMapper());

    private static AnalyzeResponse mlResponse() {
        Prediction p = new Prediction("नकारात्मक", 0.9, List.of(new LabelScore("नकारात्मक", 0.9)),
                "baseline", false, null, false);
        return new AnalyzeResponse("sentiment", "service dhilo", "service ढिलो", null, p, p, false,
                List.of(), "occlusion", List.of(), Map.of("total", 2.0), null);
    }

    @Test
    void analyzePersistsUnderTaskSpecificToolAndReturnsRecordId() {
        when(ml.analyze(any())).thenReturn(mlResponse());
        when(repo.save(any())).thenAnswer(inv -> {
            AnalysisRecord r = inv.getArgument(0);
            r.setId("abc123");
            return r;
        });

        AnalyzeResponse res = service.analyze(new AnalyzeRequest("service dhilo", null, null, null, null));

        assertThat(res.recordId()).isEqualTo("abc123");
        ArgumentCaptor<AnalysisRecord> saved = ArgumentCaptor.forClass(AnalysisRecord.class);
        verify(repo).save(saved.capture());
        assertThat(saved.getValue().getTool()).isEqualTo("analyze:sentiment");
        assertThat(saved.getValue().getModelTier()).isEqualTo("baseline");
        assertThat(saved.getValue().getResult()).containsKey("model_input");
    }

    @Test
    void persistenceFailureDoesNotBreakTheResponse() {
        when(ml.analyze(any())).thenReturn(mlResponse());
        when(repo.save(any())).thenThrow(new RuntimeException("mongo down"));

        AnalyzeResponse res = service.analyze(new AnalyzeRequest("service dhilo", "sentiment", null, null, null));

        assertThat(res.prediction().label()).isEqualTo("नकारात्मक");
        assertThat(res.recordId()).isNull();
    }
}
