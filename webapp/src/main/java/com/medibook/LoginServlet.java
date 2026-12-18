package com.medibook;

import com.google.gson.JsonObject;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.net.http.HttpResponse;
import java.util.LinkedHashMap;
import java.util.Map;

/** login.jsp -> Patient Service POST /api/patients/login, then keeps patient_id in the session. */
@WebServlet("/login")
public class LoginServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        req.getRequestDispatcher("/login.jsp").forward(req, resp);
    }

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        req.setCharacterEncoding("UTF-8");

        Map<String, String> body = new LinkedHashMap<>();
        body.put("email", req.getParameter("email") == null ? "" : req.getParameter("email").trim());
        body.put("password", req.getParameter("password") == null ? "" : req.getParameter("password"));

        try {
            HttpResponse<String> r = ApiClient.post(Config.PATIENT_URL + "/api/patients/login", body);
            if (r.statusCode() == 200) {
                JsonObject j = ApiClient.json(r);
                if (req.getSession(false) != null) {
                    req.changeSessionId();      // new session id after login (session fixation)
                }
                HttpSession session = req.getSession(true);
                session.setAttribute("patient_id", j.get("patient_id").getAsInt());
                session.setAttribute("patient_name", j.get("name").getAsString());
                resp.sendRedirect(req.getContextPath() + "/doctors");   // index.jsp page (DoctorServlet)
                return;
            }
            showError(req, resp, ApiClient.errorMessage(r));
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
        req.getRequestDispatcher("/login.jsp").forward(req, resp);
    }
}
