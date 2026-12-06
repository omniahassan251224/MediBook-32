package com.medibook;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

/** Reads config.properties once. No URL is hard-coded anywhere else (ground rule 6). */
public final class Config {
    private static final Properties P = new Properties();

    static {
        try (InputStream in = Config.class.getClassLoader().getResourceAsStream("config.properties")) {
            if (in == null) throw new IllegalStateException("config.properties not found");
            P.load(in);
        } catch (IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static final int TEAM_NUMBER = Integer.parseInt(P.getProperty("team.number"));
    public static final String CLINIC_NAME = "MediBook-" + TEAM_NUMBER;

    public static final String APPOINTMENT_URL = P.getProperty("appointment.url");
    public static final String DOCTOR_URL = P.getProperty("doctor.url");
    public static final String BILLING_URL = P.getProperty("billing.url");
    public static final String PATIENT_URL = P.getProperty("patient.url");
    public static final String NOTIFICATION_URL = P.getProperty("notification.url");

    private Config() {}
}
