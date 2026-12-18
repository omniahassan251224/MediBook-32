package com.medibook;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** myappointments.jsp -> Patient GET /api/patients/{id}/appointments */
@WebServlet("/my-appointments")
public class MyAppointmentsServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        HttpSession session = req.getSession();
        Object patientId = session.getAttribute("patient_id");
        if (patientId == null) {
            resp.sendRedirect(req.getContextPath() + "/login.jsp");
            return;
        }

        // messages left by CancelServlet (shown once)
        req.setAttribute("message", session.getAttribute("flashMessage"));
        req.setAttribute("error", session.getAttribute("flashError"));
        session.removeAttribute("flashMessage");
        session.removeAttribute("flashError");

        List<Map<String, Object>> appointments = new ArrayList<>();
        try {
            HttpResponse<String> r = ApiClient.get(
                    Config.PATIENT_URL + "/api/patients/" + patientId + "/appointments");
            if (r.statusCode() != 200) {
                req.setAttribute("error", ApiClient.errorMessage(r));
            } else {
                JsonArray arr = extractArray(JsonParser.parseString(r.body()));
                for (JsonElement el : arr) {
                    if (!el.isJsonObject()) continue;
                    appointments.add(toRow(el.getAsJsonObject()));
                }
            }
        } catch (IOException e) {
            req.setAttribute("error", ApiClient.UNAVAILABLE_MESSAGE);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            req.setAttribute("error", ApiClient.UNAVAILABLE_MESSAGE);
        }

        req.setAttribute("appointments", appointments);
        req.getRequestDispatcher("/myappointments.jsp").forward(req, resp);
    }

    /** Accepts either [ ... ] or {"appointments": [ ... ]}. */
    private static JsonArray extractArray(JsonElement root) {
        if (root.isJsonArray()) return root.getAsJsonArray();
        if (root.isJsonObject() && root.getAsJsonObject().has("appointments")
                && root.getAsJsonObject().get("appointments").isJsonArray()) {
            return root.getAsJsonObject().getAsJsonArray("appointments");
        }
        return new JsonArray();
    }

    private static Map<String, Object> toRow(JsonObject o) {
        JsonObject doctor = o.has("doctor") && o.get("doctor").isJsonObject() ? o.getAsJsonObject("doctor") : new JsonObject();
        JsonObject slot = o.has("slot") && o.get("slot").isJsonObject() ? o.getAsJsonObject("slot") : new JsonObject();

        String status = str(o, "status");
        String doctorName = first(str(o, "doctor_name", "doctorName"), str(doctor, "name"));
        String date = first(str(o, "slot_date", "date"), str(slot, "slot_date", "date"));
        String time = first(str(o, "start_time", "time"), str(slot, "start_time", "time"));

        Map<String, Object> row = new LinkedHashMap<>();
        row.put("id", str(o, "appointment_id", "id"));
        row.put("status", status);
        row.put("doctorName", doctorName);
        row.put("date", date);
        row.put("time", time);
        row.put("reason", str(o, "reason"));
        row.put("canCancel", !status.equalsIgnoreCase("CANCELLED") && !status.equalsIgnoreCase("COMPLETED"));
        return row;
    }

    private static String first(String a, String b) {
        return a.isEmpty() ? b : a;
    }

    private static String str(JsonObject o, String... keys) {
        for (String k : keys) {
            if (o.has(k) && o.get(k).isJsonPrimitive()) return o.get(k).getAsString();
        }
        return "";
    }
}