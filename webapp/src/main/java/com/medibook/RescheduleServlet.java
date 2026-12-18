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

/**
 * F2 reschedule (bonus), from the Reschedule button on myappointments.jsp.
 *
 * GET  /reschedule?appointment_id=N
 *      Appointment GET /api/appointments/N        (must belong to the logged-in patient)
 *      Doctor & Schedule GET /api/doctors/{id}    (doctor name)
 *      Doctor & Schedule GET /api/doctors/{id}/slots (free slots of the same doctor)
 *      -> reschedule.jsp
 *
 * POST /reschedule   appointment_id, new_slot_id
 *      Appointment PUT /api/appointments/{id}/reschedule  body {"new_slot_id": ...}
 *      -> back to /my-appointments with a message
 */
@WebServlet("/reschedule")
public class RescheduleServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        HttpSession session = req.getSession();
        Integer patientId = (Integer) session.getAttribute("patient_id");
        if (patientId == null) {
            resp.sendRedirect(req.getContextPath() + "/login.jsp");
            return;
        }

        Integer appointmentId = parsePositiveInt(req.getParameter("appointment_id"));
        if (appointmentId == null) {
            resp.sendRedirect(req.getContextPath() + "/my-appointments");
            return;
        }

        try {
            // The appointment must exist and belong to the logged-in patient.
            HttpResponse<String> apptReply = ApiClient.get(
                    Config.APPOINTMENT_URL + "/api/appointments/" + appointmentId);
            if (apptReply.statusCode() == 404) {
                showError(req, resp, "Appointment " + appointmentId + " was not found",
                        "/my-appointments");
                return;
            }
            if (apptReply.statusCode() != 200) {
                showError(req, resp, ApiClient.errorMessage(apptReply), "/my-appointments");
                return;
            }
            JsonObject appt = ApiClient.json(apptReply);
            if (appt.get("patient_id").getAsInt() != patientId) {
                showError(req, resp, "Appointment " + appointmentId + " was not found",
                        "/my-appointments");
                return;
            }
            if (!"CONFIRMED".equals(appt.get("status").getAsString())) {
                showError(req, resp,
                        "Only a CONFIRMED appointment can be rescheduled", "/my-appointments");
                return;
            }

            int doctorId = appt.get("doctor_id").getAsInt();
            int currentSlotId = appt.get("slot_id").getAsInt();

            // Doctor name for the page heading.
            HttpResponse<String> doctorReply = ApiClient.get(
                    Config.DOCTOR_URL + "/api/doctors/" + doctorId);
            if (doctorReply.statusCode() != 200) {
                showError(req, resp, ApiClient.errorMessage(doctorReply), "/my-appointments");
                return;
            }
            String doctorName = ApiClient.json(doctorReply).get("name").getAsString();

            // Free slots of the same doctor (BOOKED ones are not returned by the service).
            HttpResponse<String> slotsReply = ApiClient.get(
                    Config.DOCTOR_URL + "/api/doctors/" + doctorId + "/slots");
            if (slotsReply.statusCode() != 200) {
                showError(req, resp, ApiClient.errorMessage(slotsReply), "/my-appointments");
                return;
            }

            JsonArray array = JsonParser.parseString(slotsReply.body()).getAsJsonArray();
            Map<String, List<Map<String, Object>>> slotsByDate = new LinkedHashMap<>();
            for (JsonElement el : array) {
                JsonObject s = el.getAsJsonObject();
                if (s.get("slot_id").getAsInt() == currentSlotId) {
                    continue;
                }
                String slotDate = s.get("slot_date").getAsString();
                Map<String, Object> slot = new LinkedHashMap<>();
                slot.put("slotId", s.get("slot_id").getAsInt());
                slot.put("time", s.get("start_time").getAsString());
                slotsByDate.computeIfAbsent(slotDate, k -> new ArrayList<>()).add(slot);
            }

            req.setAttribute("appointmentId", appointmentId);
            req.setAttribute("doctorId", doctorId);
            req.setAttribute("doctorName", doctorName);
            req.setAttribute("slotsByDate", slotsByDate);
            req.getRequestDispatcher("/reschedule.jsp").forward(req, resp);

        } catch (IOException e) {
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE, "/my-appointments");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE, "/my-appointments");
        }
    }

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        HttpSession session = req.getSession();
        if (session.getAttribute("patient_id") == null) {
            resp.sendRedirect(req.getContextPath() + "/login.jsp");
            return;
        }

        Integer appointmentId = parsePositiveInt(req.getParameter("appointment_id"));
        Integer newSlotId = parsePositiveInt(req.getParameter("new_slot_id"));
        if (appointmentId == null || newSlotId == null) {
            showError(req, resp, "Please pick a valid new slot", "/my-appointments");
            return;
        }

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("new_slot_id", newSlotId);

        try {
            HttpResponse<String> reply = ApiClient.put(
                    Config.APPOINTMENT_URL + "/api/appointments/" + appointmentId + "/reschedule",
                    body);
            if (reply.statusCode() == 200) {
                session.setAttribute("flashMessage",
                        "Appointment #" + appointmentId + " was rescheduled");
                resp.sendRedirect(req.getContextPath() + "/my-appointments");
                return;
            }
            // 404 / 409 / 400 / 503: show the service's message, never a stack trace.
            showError(req, resp, ApiClient.errorMessage(reply), "/my-appointments");
        } catch (IOException e) {
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE, "/my-appointments");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE, "/my-appointments");
        }
    }

    private void showError(HttpServletRequest req, HttpServletResponse resp, String message, String back)
            throws ServletException, IOException {
        req.setAttribute("error", message);
        req.setAttribute("backUrl", req.getContextPath() + back);
        req.getRequestDispatcher("/error.jsp").forward(req, resp);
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
