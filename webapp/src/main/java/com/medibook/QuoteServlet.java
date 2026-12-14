package com.medibook;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.net.http.HttpResponse;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

/**
 * book.jsp -> Billing POST /api/billing/quote (price breakdown, saves nothing).
 * Also reads the doctor and the slot from Doctor & Schedule to show the booking summary.
 */
@WebServlet("/book")
public class QuoteServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        Integer doctorId = parsePositiveInt(req.getParameter("doctor_id"));
        Integer slotId = parsePositiveInt(req.getParameter("slot_id"));
        if (doctorId == null || slotId == null) {
            resp.sendRedirect(req.getContextPath() + "/doctors");
            return;
        }
        int patientId = (Integer) req.getSession().getAttribute("patient_id");

        try {
            HttpResponse<String> doctorReply = ApiClient.get(Config.DOCTOR_URL + "/api/doctors/" + doctorId);
            if (doctorReply.statusCode() != 200) {
                showError(req, resp, ApiClient.errorMessage(doctorReply));
                return;
            }
            JsonObject d = ApiClient.json(doctorReply);

            HttpResponse<String> slotReply = ApiClient.get(Config.DOCTOR_URL + "/api/slots/" + slotId);
            if (slotReply.statusCode() != 200) {
                showError(req, resp, ApiClient.errorMessage(slotReply));
                return;
            }
            JsonObject s = ApiClient.json(slotReply);
            if (s.get("doctor_id").getAsInt() != doctorId) {
                showError(req, resp, "This slot does not belong to the selected doctor");
                return;
            }
            if (!"AVAILABLE".equals(s.get("status").getAsString())) {
                showError(req, resp, "Slot " + slotId + " is already booked, please pick another one");
                return;
            }

            Map<String, Object> quoteBody = new LinkedHashMap<>();
            quoteBody.put("patient_id", patientId);
            quoteBody.put("doctor_id", doctorId);

            HttpResponse<String> quoteReply = ApiClient.post(Config.BILLING_URL + "/api/billing/quote", quoteBody);
            if (quoteReply.statusCode() != 200) {
                showError(req, resp, ApiClient.errorMessage(quoteReply));
                return;
            }
            JsonObject q = ApiClient.json(quoteReply);

            Map<String, Object> doctor = new LinkedHashMap<>();
            doctor.put("doctorId", doctorId);
            doctor.put("name", d.get("name").getAsString());
            doctor.put("specialty", d.get("specialty").getAsString());
            doctor.put("room", d.get("room").isJsonNull() ? "" : d.get("room").getAsString());

            Map<String, Object> slot = new LinkedHashMap<>();
            slot.put("slotId", slotId);
            slot.put("date", s.get("slot_date").getAsString());
            slot.put("time", s.get("start_time").getAsString());

            Map<String, Object> quote = new LinkedHashMap<>();
            quote.put("consultationFee", money(q.get("consultation_fee")));
            quote.put("loyaltyDiscount", money(q.get("loyalty_discount")));
            quote.put("insurancePlan", q.get("insurance_plan").isJsonNull() ? "None" : q.get("insurance_plan").getAsString());
            quote.put("insuranceCovered", money(q.get("insurance_covered")));
            quote.put("bookingFee", money(q.get("booking_fee")));
            quote.put("total", money(q.get("total")));

            req.setAttribute("doctor", doctor);
            req.setAttribute("slot", slot);
            req.setAttribute("quote", quote);
            req.getRequestDispatcher("/book.jsp").forward(req, resp);

        } catch (IOException e) {
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE);
        }
    }

    static String money(JsonElement value) {
        return String.format(Locale.US, "%.2f EGP", value.getAsDouble());
    }

    private void showError(HttpServletRequest req, HttpServletResponse resp, String message)
            throws ServletException, IOException {
        req.setAttribute("error", message);
        req.getRequestDispatcher("/book.jsp").forward(req, resp);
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
