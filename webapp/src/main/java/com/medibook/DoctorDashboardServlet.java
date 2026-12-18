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

import java.io.IOException;
import java.net.URLEncoder;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * F1 doctor dashboard (doctor.jsp).
 *
 * GET  /doctor?doctor_id=1&date=2026-12-27
 *      Doctor & Schedule GET /api/doctors              (the doctor dropdown)
 *      Appointment GET /api/appointments?doctor_id=&date=  (that day's appointments)
 *      Patient GET /api/patients/{id}                  (patient name, for each appointment)
 *      Doctor & Schedule GET /api/slots/{id}            (time, for each appointment)
 *
 * POST /doctor   ("Mark completed")
 *      Appointment PUT /api/appointments/{id}/complete
 */
@WebServlet("/doctor")
public class DoctorDashboardServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        Integer doctorId = parsePositiveInt(req.getParameter("doctor_id"));
        String date = req.getParameter("date") == null ? "" : req.getParameter("date").trim();

        try {
            // 1. All doctors, for the dropdown.
            HttpResponse<String> doctorsReply = ApiClient.get(Config.DOCTOR_URL + "/api/doctors");
            if (doctorsReply.statusCode() != 200) {
                showError(req, resp, ApiClient.errorMessage(doctorsReply), "/doctors");
                return;
            }
            req.setAttribute("doctors", doctorList(doctorsReply));
            req.setAttribute("doctorId", doctorId);
            req.setAttribute("date", date);

            // 2. If a doctor and a date were picked, load that day's appointments.
            if (doctorId != null && !date.isEmpty()) {
                if (!isValidDate(date)) {
                    showError(req, resp, "Please pick a valid date (YYYY-MM-DD)", "/doctor");
                    return;
                }

                String url = Config.APPOINTMENT_URL + "/api/appointments?doctor_id=" + doctorId
                        + "&date=" + URLEncoder.encode(date, StandardCharsets.UTF_8);
                HttpResponse<String> reply = ApiClient.get(url);
                if (reply.statusCode() != 200) {
                    showError(req, resp, ApiClient.errorMessage(reply), "/doctor");
                    return;
                }

                req.setAttribute("appointments", appointmentRows(reply));
                req.setAttribute("searched", true);
            }

            // After "Mark completed" we come back here with ?done=<appointment id>.
            req.setAttribute("done", parsePositiveInt(req.getParameter("done")));
            req.getRequestDispatcher("/doctor.jsp").forward(req, resp);

        } catch (IOException e) {
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE, "/doctor");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE, "/doctor");
        }
    }

    /** "Mark completed" button: Appointment PUT /api/appointments/{id}/complete (section 6.3). */
    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        Integer appointmentId = parsePositiveInt(req.getParameter("appointment_id"));
        Integer doctorId = parsePositiveInt(req.getParameter("doctor_id"));
        String date = req.getParameter("date") == null ? "" : req.getParameter("date").trim();

        // Where to go back to: the same doctor and date.
        String back = "/doctor";
        if (doctorId != null && isValidDate(date)) {
            back += "?doctor_id=" + doctorId + "&date=" + date;
        }

        if (appointmentId == null) {
            resp.sendRedirect(req.getContextPath() + back);
            return;
        }

        try {
            HttpResponse<String> reply = ApiClient.put(
                    Config.APPOINTMENT_URL + "/api/appointments/" + appointmentId + "/complete");
            if (reply.statusCode() != 200) {
                showError(req, resp, ApiClient.errorMessage(reply), back);
                return;
            }
            // Post/Redirect/Get: refreshing the page does not send "complete" again.
            String sep = back.contains("?") ? "&" : "?";
            resp.sendRedirect(req.getContextPath() + back + sep + "done=" + appointmentId);

        } catch (IOException e) {
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE, back);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE, back);
        }
    }

    // ------------------------------------------------------------------

    private static List<Map<String, Object>> doctorList(HttpResponse<String> reply) {
        JsonArray array = JsonParser.parseString(reply.body()).getAsJsonArray();
        List<Map<String, Object>> doctors = new ArrayList<>();
        for (JsonElement e : array) {
            JsonObject d = e.getAsJsonObject();
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("doctorId", d.get("doctor_id").getAsInt());
            row.put("name", d.get("name").getAsString());
            row.put("specialty", d.get("specialty").getAsString());
            doctors.add(row);
        }
        return doctors;
    }

    /** One row per appointment: time, number, patient name, reason, status. Sorted by time. */
    private static List<Map<String, Object>> appointmentRows(HttpResponse<String> reply)
            throws IOException, InterruptedException {
        JsonArray array = JsonParser.parseString(reply.body()).getAsJsonArray();
        List<Map<String, Object>> rows = new ArrayList<>();
        for (JsonElement e : array) {
            JsonObject a = e.getAsJsonObject();
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("appointmentId", a.get("appointment_id").getAsInt());
            row.put("time", slotTime(a));
            row.put("patientName", patientName(a.get("patient_id").getAsInt()));
            row.put("reason", text(a, "reason"));
            row.put("status", text(a, "status"));
            rows.add(row);
        }
        rows.sort(Comparator.comparing(r -> (String) r.get("time")));
        return rows;
    }

    /** The appointments table has no time: use start_time if the reply has it, else ask Doctor & Schedule. */
    private static String slotTime(JsonObject a) throws IOException, InterruptedException {
        if (a.has("start_time") && !a.get("start_time").isJsonNull()) {
            return a.get("start_time").getAsString();
        }
        HttpResponse<String> r = ApiClient.get(Config.DOCTOR_URL + "/api/slots/" + a.get("slot_id").getAsInt());
        return r.statusCode() == 200 ? ApiClient.json(r).get("start_time").getAsString() : "";
    }

    /** Patient name from the Patient Service; if it cannot answer, show the id instead of failing the page. */
    private static String patientName(int patientId) {
        try {
            HttpResponse<String> r = ApiClient.get(Config.PATIENT_URL + "/api/patients/" + patientId);
            if (r.statusCode() == 200) {
                return ApiClient.json(r).get("name").getAsString();
            }
        } catch (IOException e) {
            // Patient Service is down: fall through to the id.
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        return "Patient #" + patientId;
    }

    private static String text(JsonObject o, String key) {
        return o.has(key) && !o.get(key).isJsonNull() ? o.get(key).getAsString() : "";
    }

    private static boolean isValidDate(String date) {
        try {
            LocalDate.parse(date);   // YYYY-MM-DD
            return true;
        } catch (DateTimeParseException e) {
            return false;
        }
    }

    private static Integer parsePositiveInt(String value) {
        try {
            int parsed = Integer.parseInt(value);
            return parsed > 0 ? parsed : null;
        } catch (NumberFormatException e) {
            return null;
        }
    }

    /** Every error goes to error.jsp with the service's message (never a stack trace). */
    private void showError(HttpServletRequest req, HttpServletResponse resp, String message, String back)
            throws ServletException, IOException {
        req.setAttribute("error", message);
        req.setAttribute("backUrl", req.getContextPath() + back);
        req.getRequestDispatcher("/error.jsp").forward(req, resp);
    }
}
