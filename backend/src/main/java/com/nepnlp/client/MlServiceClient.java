package com.nepnlp.client;

import com.nepnlp.dto.AnalyzeRequest;
import com.nepnlp.dto.AnalyzeResponse;
import com.nepnlp.dto.ClassificationResponse;
import com.nepnlp.dto.NormalizeRequest;
import com.nepnlp.dto.NormalizeResponse;
import com.nepnlp.dto.SentimentExplainResponse;
import com.nepnlp.dto.SpellCheckResponse;
import com.nepnlp.dto.TextRequest;
import com.nepnlp.dto.TranslationRequest;
import com.nepnlp.dto.TranslationResponse;
import com.nepnlp.dto.TransliterationResponse;
import java.util.Map;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class MlServiceClient {

    private final RestClient client;

    public MlServiceClient(RestClient mlRestClient) {
        this.client = mlRestClient;
    }

    public ClassificationResponse classifyNews(String text) {
        return client.post().uri("/news/classify")
                .body(new TextRequest(text))
                .retrieve().body(ClassificationResponse.class);
    }

    public ClassificationResponse analyzeSentiment(String text) {
        return client.post().uri("/sentiment")
                .body(new TextRequest(text))
                .retrieve().body(ClassificationResponse.class);
    }

    /** Sentiment + the polarity words that drove it (for the UI's "why?" view). */
    public SentimentExplainResponse explainSentiment(String text) {
        return client.post().uri("/sentiment/explain")
                .body(new TextRequest(text))
                .retrieve().body(SentimentExplainResponse.class);
    }

    public SpellCheckResponse spellcheck(String text) {
        return client.post().uri("/spellcheck")
                .body(new TextRequest(text))
                .retrieve().body(SpellCheckResponse.class);
    }

    public TranslationResponse translate(TranslationRequest req) {
        return client.post().uri("/translate")
                .body(req)
                .retrieve().body(TranslationResponse.class);
    }

    public TransliterationResponse transliterate(String text) {
        return client.post().uri("/transliterate")
                .body(new TextRequest(text))
                .retrieve().body(TransliterationResponse.class);
    }

    /** Full nepnorm trace (original -> steps -> normalized, with script detection). */
    public NormalizeResponse normalize(NormalizeRequest req) {
        return client.post().uri("/normalize")
                .body(req)
                .retrieve().body(NormalizeResponse.class);
    }

    /** Normalize -> classify -> explain, plus the raw-input prediction for comparison. */
    public AnalyzeResponse analyze(AnalyzeRequest req) {
        return client.post().uri("/analyze")
                .body(req)
                .retrieve().body(AnalyzeResponse.class);
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> info() {
        return client.get().uri("/info").retrieve().body(Map.class);
    }
}
