package com.medibook;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.net.URLEncoder;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/** index.jsp -> Doctor & Schedule GET /api/doctors (specialty filter is optional). */
@WebServlet("/doctors")
public class DoctorServlet extends HttpServlet {

    private static final List<String> SPECIALTIES =
            List.of("Cardiology", "ENT", "Dermatology", "Pediatrics", "Dentistry");

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        String specialty = req.getParameter("specialty") == null ? "" : req.getParameter("specialty").trim();

        String url = Config.DOCTOR_URL + "/api/doctors";
        if (!specialty.isEmpty()) {
            url += "?specialty=" + URLEncoder.encode(specialty, StandardCharsets.UTF_8);
        }

        try {
            HttpResponse<String> r = ApiClient.get(url);
            if (r.statusCode() != 200) {
                showError(req, resp, specialty, ApiClient.errorMessage(r));
                return;
            }

            JsonArray array = JsonParser.parseString(r.body()).getAsJsonArray();
            List<Map<String, Object>> doctors = new ArrayList<>();
            for (int i = 0; i < array.size(); i++) {
                JsonObject d = array.get(i).getAsJsonObject();
                Map<String, Object> row = new LinkedHashMap<>();
                row.put("doctorId", d.get("doctor_id").getAsInt());
                row.put("name", d.get("name").getAsString());
                row.put("specialty", d.get("specialty").getAsString());
                row.put("fee", String.format(Locale.US, "%.2f EGP", d.get("consultation_fee").getAsDouble()));
                row.put("room", d.get("room").isJsonNull() ? "" : d.get("room").getAsString());
                doctors.add(row);
            }

            req.setAttribute("doctors", doctors);
            req.setAttribute("specialty", specialty);
            req.setAttribute("specialties", SPECIALTIES);
            req.getRequestDispatcher("/index.jsp").forward(req, resp);

        } catch (IOException e) {
            showError(req, resp, specialty, ApiClient.UNAVAILABLE_MESSAGE);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(req, resp, specialty, ApiClient.UNAVAILABLE_MESSAGE);
        }
    }

    private void showError(HttpServletRequest req, HttpServletResponse resp, String specialty, String message)
            throws ServletException, IOException {
        req.setAttribute("error", message);
        req.setAttribute("doctors", List.of());
        req.setAttribute("specialty", specialty);
        req.setAttribute("specialties", SPECIALTIES);
        req.getRequestDispatcher("/index.jsp").forward(req, resp);
    }
}
