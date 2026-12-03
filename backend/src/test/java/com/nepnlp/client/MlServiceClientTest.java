package com.nepnlp.client;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import com.nepnlp.dto.AnalyzeRequest;
import com.nepnlp.dto.AnalyzeResponse;
import com.nepnlp.dto.NormalizeRequest;
import com.nepnlp.dto.NormalizeResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

/**
 * Contract test: the fixtures are REAL responses captured from the ML service, so these
 * tests fail if the Java DTOs drift from the Python API.
 */
class MlServiceClientTest {

    private MockRestServiceServer server;
    private MlServiceClient client;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder().baseUrl("http://ml");
        server = MockRestServiceServer.bindTo(builder).build();
        client = new MlServiceClient(builder.build());
    }

    private static String fixture(String name) throws IOException {
        return new ClassPathResource("fixtures/" + name).getContentAsString(StandardCharsets.UTF_8);
    }

    @Test
    void analyzeSendsOnlySetFieldsAndParsesNestedSnakeCaseResponse() throws IOException {
        server.expect(requestTo("http://ml/analyze"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().json(
                        "{\"text\":\"service ekdam dhilo thiyo\",\"task\":\"sentiment\"}", true))
                .andRespond(withSuccess(fixture("analyze_response.json"), MediaType.APPLICATION_JSON));

        AnalyzeResponse res = client.analyze(
                new AnalyzeRequest("service ekdam dhilo thiyo", "sentiment", null, null, null));

        assertThat(res.task()).isEqualTo("sentiment");
        assertThat(res.modelInput()).isEqualTo(res.normalization().normalized());
        assertThat(res.prediction().label()).isNotBlank();
        assertThat(res.prediction().calibrated()).isFalse();
        assertThat(res.normalization().steps()).extracting("name")
                .containsExactly("unicode", "legacy", "detect", "transliterate", "spell");
        assertThat(res.normalization().detection().isCodeMixed()).isTrue();
        assertThat(res.normalization().detection().tokens()).isNotEmpty();
        assertThat(res.withoutNormalization()).isNotNull();
        assertThat(res.timingMs()).containsKeys("normalize", "predict", "total");
        assertThat(res.explanation()).allSatisfy(e ->
                assertThat(res.modelInput().substring(e.start(), e.end())).isEqualTo(e.word()));
        assertThat(res.recordId()).isNull();
        server.verify();
    }

    @Test
    void normalizeParsesTrace() throws IOException {
        server.expect(requestTo("http://ml/normalize"))
                .andRespond(withSuccess(fixture("normalize_response.json"), MediaType.APPLICATION_JSON));

        NormalizeResponse res = client.normalize(new NormalizeRequest("yo movie ekdam ramro cha", null));

        assertThat(res.normalized()).isEqualTo("यो movie एकदम राम्रो छ");
        assertThat(res.detection().dominant()).isEqualTo("roman_nepali");
        assertThat(res.steps().get(3).changed()).isTrue();
        assertThat(res.steps().get(3).details()).containsEntry("mode", "script-aware");
        assertThat(res.totalMs()).isGreaterThanOrEqualTo(0);
    }
}
