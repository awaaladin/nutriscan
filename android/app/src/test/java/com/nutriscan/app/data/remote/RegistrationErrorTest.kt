package com.nutriscan.app.data.remote

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class RegistrationErrorTest {
    @Test
    fun missingConsentSaysSo() {
        val body = """{"accept_terms":["This field is required."],"health_consent":["This field is required."]}"""
        val message = describeRegistrationFailure(400, body)
        assertTrue(message, message.contains("Terms"))
        assertTrue(message, !message.contains("already taken"))
    }

    @Test
    fun takenNameSaysTaken() {
        val body = """{"username":["A user with that username already exists."]}"""
        assertEquals("That username or email is already taken.", describeRegistrationFailure(400, body))
    }

    @Test
    fun weakPasswordShowsTheServersReason() {
        val body = """{"password":["This password is too short. It must contain at least 8 characters."]}"""
        assertEquals("This password is too short. It must contain at least 8 characters.", describeRegistrationFailure(400, body))
    }

    @Test
    fun badEmailAsksForAValidOne() {
        assertEquals("Please enter a valid email address.", describeRegistrationFailure(400, """{"email":["Enter a valid email address."]}"""))
    }

    @Test
    fun unreadableBodyFallsBackToGenericText() {
        assertEquals(friendlyErrorMessage(400), describeRegistrationFailure(400, "<html>Bad gateway</html>"))
        assertEquals(friendlyErrorMessage(400), describeRegistrationFailure(400, null))
    }

    @Test
    fun otherStatusesUseTheirOwnText() {
        assertEquals(friendlyErrorMessage(500), describeRegistrationFailure(500, "{}"))
    }
}
