package com.medibook;

import com.google.gson.Gson;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

/** Shared helper: servlets call the Flask services only through this class. */
public final class ApiClient {
    public static final String UNAVAILABLE_MESSAGE =
            "This service is temporarily unavailable, please try again";

    private static final Gson GSON = new Gson();
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private ApiClient() {}

    /** POST a body (built by Gson, never by string concatenation). */
    public static HttpResponse<String> post(String url, Object body) throws IOException, InterruptedException {
        HttpRequest req = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(GSON.toJson(body)))
                .build();
        return CLIENT.send(req, HttpResponse.BodyHandlers.ofString());
    }

    public static HttpResponse<String> get(String url) throws IOException, InterruptedException {
        HttpRequest req = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
        return CLIENT.send(req, HttpResponse.BodyHandlers.ofString());
    }

    /** PUT with no body (cancel, complete, reserve, release). */
    public static HttpResponse<String> put(String url) throws IOException, InterruptedException {
        HttpRequest req = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5))
                .PUT(HttpRequest.BodyPublishers.noBody())
                .build();
        return CLIENT.send(req, HttpResponse.BodyHandlers.ofString());
    }

    /** PUT with a JSON body (F2 reschedule: {"new_slot_id": ...}). */
    public static HttpResponse<String> put(String url, Object body) throws IOException, InterruptedException {
        HttpRequest req = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(GSON.toJson(body)))
                .build();
        return CLIENT.send(req, HttpResponse.BodyHandlers.ofString());
    }

    public static JsonObject json(HttpResponse<String> response) {
        return JsonParser.parseString(response.body()).getAsJsonObject();
    }

    /** Pulls error.message out of {"error": {"code": "...", "message": "..."}}. */
    public static String errorMessage(HttpResponse<String> response) {
        try {
            return json(response).getAsJsonObject("error").get("message").getAsString();
        } catch (Exception e) {
            return "Unexpected error (HTTP " + response.statusCode() + ")";
        }
    }
}
