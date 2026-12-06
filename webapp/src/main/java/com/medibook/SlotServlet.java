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

/** slots.jsp -> Doctor & Schedule GET /api/doctors/{id}/slots (date filter is optional). */
@WebServlet("/slots")
public class SlotServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        Integer doctorId = parsePositiveInt(req.getParameter("doctor_id"));
        if (doctorId == null) {
            resp.sendRedirect(req.getContextPath() + "/doctors");
            return;
        }

        String date = req.getParameter("date") == null ? "" : req.getParameter("date").trim();

        try {
            HttpResponse<String> doctorReply = ApiClient.get(Config.DOCTOR_URL + "/api/doctors/" + doctorId);
            if (doctorReply.statusCode() != 200) {
                showError(req, resp, date, ApiClient.errorMessage(doctorReply));
                return;
            }
            Map<String, Object> doctor = doctorMap(ApiClient.json(doctorReply));

            String url = Config.DOCTOR_URL + "/api/doctors/" + doctorId + "/slots";
            if (!date.isEmpty()) {
                url += "?date=" + URLEncoder.encode(date, StandardCharsets.UTF_8);
            }

            HttpResponse<String> slotsReply = ApiClient.get(url);
            if (slotsReply.statusCode() != 200) {
                req.setAttribute("doctor", doctor);
                showError(req, resp, date, ApiClient.errorMessage(slotsReply));
                return;
            }

            JsonArray array = JsonParser.parseString(slotsReply.body()).getAsJsonArray();

            // The service returns AVAILABLE slots sorted by date and time: group them by date.
            Map<String, List<Map<String, Object>>> slotsByDate = new LinkedHashMap<>();
            for (int i = 0; i < array.size(); i++) {
                JsonObject s = array.get(i).getAsJsonObject();
                String slotDate = s.get("slot_date").getAsString();

                Map<String, Object> slot = new LinkedHashMap<>();
                slot.put("slotId", s.get("slot_id").getAsInt());
                slot.put("time", s.get("start_time").getAsString());
                slot.put("status", s.get("status").getAsString());

                slotsByDate.computeIfAbsent(slotDate, key -> new ArrayList<>()).add(slot);
            }

            req.setAttribute("doctor", doctor);
            req.setAttribute("slotsByDate", slotsByDate);
            req.setAttribute("date", date);
            req.getRequestDispatcher("/slots.jsp").forward(req, resp);

        } catch (IOException e) {
            showError(req, resp, date, ApiClient.UNAVAILABLE_MESSAGE);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(req, resp, date, ApiClient.UNAVAILABLE_MESSAGE);
        }
    }

    private static Map<String, Object> doctorMap(JsonObject d) {
        Map<String, Object> doctor = new LinkedHashMap<>();
        doctor.put("doctorId", d.get("doctor_id").getAsInt());
        doctor.put("name", d.get("name").getAsString());
        doctor.put("specialty", d.get("specialty").getAsString());
        doctor.put("fee", String.format(Locale.US, "%.2f EGP", d.get("consultation_fee").getAsDouble()));
        doctor.put("room", d.get("room").isJsonNull() ? "" : d.get("room").getAsString());
        return doctor;
    }

    private void showError(HttpServletRequest req, HttpServletResponse resp, String date, String message)
            throws ServletException, IOException {
        req.setAttribute("error", message);
        req.setAttribute("date", date);
        req.setAttribute("slotsByDate", Map.of());
        req.getRequestDispatcher("/slots.jsp").forward(req, resp);
    }

    private static Integer parsePositiveInt(String value) {
        try {
            int parsed = Integer.parseInt(value);
            return parsed > 0 ? parsed : null;
        } catch (NumberFormatException e) {
            return null;
        }
    }
}
