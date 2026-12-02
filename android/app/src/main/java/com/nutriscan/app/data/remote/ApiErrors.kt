package com.nutriscan.app.data.remote

import com.google.gson.Gson
import retrofit2.Response

/** Turns an HTTP status code into copy a user can actually act on. */
fun friendlyErrorMessage(code: Int): String = when (code) {
    400 -> "Please check your details and try again."
    401 -> "Your session expired. Please log in again."
    402 -> "That subscription isn't active."
    409 -> "This purchase is already linked to another account."
    502, 503 -> "Subscriptions aren't available right now. Please try again shortly."
    403 -> "You don't have access to do that."
    404 -> "We couldn't find that."
    in 500..599 -> "Something went wrong on our end. Please try again shortly."
    else -> "Something went wrong. Please try again."
}

/** The structured error body the server sends for photo identification:
 * a user-facing [detail], a stable [reason] code, and whether better photos
 * ([retake]) could fix it. */
data class ServerError(
    val detail: String? = null,
    val reason: String? = null,
    val retake: Boolean = false,
    // A fixed safety message (e.g. call 112) the server attaches even when the AI is down.
    val notice: String? = null,
)

fun parseServerError(response: Response<*>): ServerError? = try {
    response.errorBody()?.string()?.let { Gson().fromJson(it, ServerError::class.java) }
} catch (_: Exception) {
    null // body wasn't JSON (e.g. a gateway error page)
}

/** An error message that says what happened. Pass the already-parsed [error]
 * when the caller has read the body (it can only be read once); otherwise it is
 * parsed here. Falls back to the HTTP status for cases where the server gave no
 * explanation of its own. */
fun describeFailure(code: Int, error: ServerError?): String {
    error?.detail?.takeIf { it.isNotBlank() }?.let { return it }
    return when (code) {
        504 -> "The server took too long to respond (timeout, HTTP 504). Please try again."
        502, 503 -> "The server is temporarily unavailable (HTTP $code). Please try again shortly."
        in 500..599 -> "The server hit an error (HTTP $code). Please try again shortly."
        else -> "${friendlyErrorMessage(code)} (HTTP $code)"
    }
}

fun describeFailure(response: Response<*>): String = describeFailure(response.code(), parseServerError(response))

/** Says what was wrong with a sign-up the server refused. A 400 can mean a missing consent box, a weak password
 * or a taken name, so it must not always claim the name is taken. [body] is the raw error body, if any. */
fun describeRegistrationFailure(code: Int, body: String?): String {
    if (code != 400) return friendlyErrorMessage(code)
    @Suppress("UNCHECKED_CAST")
    val fields: Map<String, Any?> = try {
        (Gson().fromJson(body, Map::class.java) as? Map<String, Any?>) ?: emptyMap()
    } catch (_: Exception) {
        emptyMap()
    }

    fun first(key: String): String? = when (val value = fields[key]) {
        is List<*> -> value.firstOrNull()?.toString()
        is String -> value
        else -> null
    }

    val username = first("username")
    val email = first("email")
    val password = first("password")
    return when {
        fields.containsKey("accept_terms") || fields.containsKey("health_consent") ->
            "Please accept the Terms and Privacy Policy and give your health-data consent to create an account."
        username?.contains("exist", ignoreCase = true) == true ||
            email?.contains("exist", ignoreCase = true) == true -> "That username or email is already taken."
        password != null -> password
        email != null -> "Please enter a valid email address."
        username != null -> username
        else -> friendlyErrorMessage(400)
    }
}
