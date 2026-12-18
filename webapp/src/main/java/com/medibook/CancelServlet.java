package com.medibook;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.net.http.HttpResponse;

/** myappointments.jsp -> Appointment PUT /api/appointments/{id}/cancel */
@WebServlet("/cancel")
public class CancelServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws IOException {
        resp.sendRedirect(req.getContextPath() + "/my-appointments");
    }

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws IOException {
        HttpSession session = req.getSession();
        Integer id = parsePositiveInt(req.getParameter("appointment_id"));
        if (id == null) {
            session.setAttribute("flashError", "Invalid appointment");
            resp.sendRedirect(req.getContextPath() + "/my-appointments");
            return;
        }

        try {
            HttpResponse<String> r = ApiClient.put(Config.APPOINTMENT_URL + "/api/appointments/" + id + "/cancel");
            if (r.statusCode() >= 200 && r.statusCode() < 300) {
                session.setAttribute("flashMessage", "Appointment #" + id + " was cancelled");
            } else {
                session.setAttribute("flashError", ApiClient.errorMessage(r));
            }
        } catch (IOException e) {
            session.setAttribute("flashError", ApiClient.UNAVAILABLE_MESSAGE);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            session.setAttribute("flashError", ApiClient.UNAVAILABLE_MESSAGE);
        }
        resp.sendRedirect(req.getContextPath() + "/my-appointments");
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