package com.medibook;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.net.http.HttpResponse;
import java.util.LinkedHashMap;
import java.util.Map;

/** register.jsp -> Patient Service POST /api/patients/register */
@WebServlet("/register")
public class RegisterServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        req.getRequestDispatcher("/register.jsp").forward(req, resp);
    }

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        req.setCharacterEncoding("UTF-8");

        Map<String, String> body = new LinkedHashMap<>();
        body.put("name", trim(req.getParameter("name")));
        body.put("email", trim(req.getParameter("email")));
        body.put("phone", trim(req.getParameter("phone")));
        body.put("password", req.getParameter("password") == null ? "" : req.getParameter("password"));
        String plan = trim(req.getParameter("insurance_plan_code"));
        if (!plan.isEmpty()) {          // "none" in the dropdown = no field at all
            body.put("insurance_plan_code", plan);
        }

        try {
            HttpResponse<String> r = ApiClient.post(Config.PATIENT_URL + "/api/patients/register", body);
            if (r.statusCode() == 201) {
                resp.sendRedirect(req.getContextPath() + "/login.jsp?registered=1");
                return;
            }
            showError(req, resp, ApiClient.errorMessage(r));
        } catch (IOException e) {                       // connection refused / timeout
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            showError(req, resp, ApiClient.UNAVAILABLE_MESSAGE);
        }
    }

    private static String trim(String s) {
        return s == null ? "" : s.trim();
    }

    private void showError(HttpServletRequest req, HttpServletResponse resp, String message)
            throws ServletException, IOException {
        req.setAttribute("error", message);
        req.getRequestDispatcher("/register.jsp").forward(req, resp);
    }
}
