package com.medibook;

import com.google.gson.JsonObject;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.net.http.HttpResponse;
import java.util.LinkedHashMap;
import java.util.Map;

/** confirmation.jsp -> Appointment POST /api/appointments/book */
@WebServlet("/confirm")
public class BookServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws IOException {
        resp.sendRedirect(req.getContextPath() + "/doctors");
    }

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        req.setCharacterEncoding("UTF-8");

        Integer doctorId = parsePositiveInt(req.getParameter("doctor_id"));
        Integer slotId = parsePositiveInt(req.getParameter("slot_id"));
        String reason = req.getParameter("reason") == null ? "" : req.getParameter("reason").trim();
        if (doctorId == null || slotId == null) {
            resp.sendRedirect(req.getContextPath() + "/doctors");
            return;
        }
        req.setAttribute("doctorId", doctorId);
        if (reason.isEmpty()) {
            showError(req, resp, "Please write the reason for the visit");
            return;
        }

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("patient_id", req.getSession().getAttribute("patient_id"));
        body.put("doctor_id", doctorId);
        body.put("slot_id", slotId);
        body.put("reason", reason);

        try {
            HttpResponse<String> r = ApiClient.post(Config.APPOINTMENT_URL + "/api/appointments/book", body);
            if (r.statusCode() != 201) {
                showError(req, resp, ApiClient.errorMessage(r));
                return;
            }

            JsonObject j = ApiClient.json(r);
            JsonObject d = j.getAsJsonObject("doctor");
            JsonObject s = j.getAsJsonObject("slot");
            JsonObject inv = j.getAsJsonObject("invoice");

            Map<String, Object> booking = new LinkedHashMap<>();
            booking.put("appointmentId", j.get("appointment_id").getAsInt());
            booking.put("status", j.get("status").getAsString());
            booking.put("doctorName", d.get("name").getAsString());
            booking.put("room", d.get("room").isJsonNull() ? "" : d.get("room").getAsString());
            booking.put("date", s.get("slot_date").getAsString());
            booking.put("time", s.get("start_time").getAsString());
            booking.put("total", QuoteServlet.money(inv.get("total")));
            booking.put("notification", j.get("notification").getAsString());

            req.setAttribute("booking", booking);
            req.getRequestDispatcher("/confirmation.jsp").forward(req, resp);

        } catch (IOException e) {
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE);
        }
    }

    private void showError(HttpServletRequest req, HttpServletResponse resp, String message)
            throws ServletException, IOException {
        req.setAttribute("error", message);
        req.getRequestDispatcher("/confirmation.jsp").forward(req, resp);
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
