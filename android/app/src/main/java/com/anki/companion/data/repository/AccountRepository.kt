package com.anki.companion.data.repository

import com.anki.companion.data.api.AnkiApiService
import com.anki.companion.data.api.dto.AccountDeleteRequest
import com.anki.companion.data.api.dto.AccountDto
import com.anki.companion.data.api.dto.DeviceDto
import com.anki.companion.data.api.dto.EmailChangeRequest
import com.anki.companion.data.api.dto.EmailCodeRequest
import com.anki.companion.data.api.dto.EmailCodeResult
import com.anki.companion.data.api.dto.ProfileUpdateRequest
import com.anki.companion.data.api.dto.PasswordChangeRequest
import com.anki.companion.data.api.dto.PasswordForgotRequest
import com.anki.companion.data.api.dto.PasswordResetRequest
import com.anki.companion.data.api.dto.SessionDto
import com.anki.companion.data.api.dto.SignInRequest
import com.anki.companion.data.api.dto.SignUpRequest
import com.anki.companion.data.api.dto.WatchCodeRequest
import com.anki.companion.data.auth.SessionStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import retrofit2.HttpException
import java.io.OutputStream
import retrofit2.Response
import javax.inject.Inject
import javax.inject.Singleton

/** Sign-in and the account itself. Signing in or up saves the session, which is what moves the app
 * past the sign-in screen; signing out or deleting the account clears it. */
@Singleton
class AccountRepository @Inject constructor(
    private val api: AnkiApiService,
    private val session: SessionStore,
) {
    suspend fun signIn(email: String, password: String) = keep(api.signIn(SignInRequest(email.trim(), password)))

    suspend fun signUp(email: String, password: String, name: String?) =
        keep(api.signUp(SignUpRequest(email.trim(), password, name?.trim()?.ifBlank { null })))

    suspend fun forgotPassword(email: String) = api.forgotPassword(PasswordForgotRequest(email.trim())).orThrow()

    suspend fun resetPassword(email: String, code: String, newPassword: String) =
        keep(api.resetPassword(PasswordResetRequest(email.trim(), code.trim(), newPassword)))

    /** Ends this device's session on the server, then locally — locally even if the server can't be
     * reached, because "sign out" must always work from the student's side. */
    suspend fun signOut() {
        try {
            api.signOut()
        } finally {
            session.clear()
        }
    }

    suspend fun account(): AccountDto = api.getAccount()

    suspend fun devices(): List<DeviceDto> = api.listDevices()

    suspend fun signOutDevice(id: String) = api.signOutDevice(id).orThrow()

    suspend fun connectWatch(code: String) = api.connectWatch(WatchCodeRequest(code)).orThrow()

    suspend fun changePassword(current: String, new: String) =
        api.changePassword(PasswordChangeRequest(current, new)).orThrow()

    suspend fun updateName(name: String) = api.updateProfile(ProfileUpdateRequest(name.trim().ifBlank { null })).orThrow()

    suspend fun sendEmailCode() = api.sendEmailCode().orThrow()

    suspend fun changeEmail(newEmail: String, password: String) =
        api.changeEmail(EmailChangeRequest(newEmail.trim(), password)).orThrow()

    /** Confirms the current email, or finishes moving to a new one — then the stored email follows. */
    suspend fun verifyEmail(code: String): EmailCodeResult {
        val result = api.verifyEmail(EmailCodeRequest(code.trim()))
        session.updateEmail(result.email)
        return result
    }

    suspend fun signOutOtherDevices() = api.signOutOtherDevices().orThrow()

    /** Streams the export into [target] without holding it in memory. */
    suspend fun exportData(target: OutputStream) = withContext(Dispatchers.IO) {
        api.exportData().use { body -> body.byteStream().use { it.copyTo(target) } }
    }

    suspend fun deleteAccount(password: String) {
        api.deleteAccount(AccountDeleteRequest(password)).orThrow()
        session.clear()
    }

    private fun keep(result: SessionDto) = session.save(result.token, result.user.email)

    /** `Response<Unit>` calls don't throw on an error status by themselves; these must. */
    private fun Response<Unit>.orThrow() {
        if (!isSuccessful) throw HttpException(this)
    }
}
