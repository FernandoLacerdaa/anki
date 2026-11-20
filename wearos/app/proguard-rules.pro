# R8 rules for the release build.
#
# Retrofit, OkHttp, Moshi (generated adapters) and Hilt ship their own consumer rules, so nothing
# needs keeping by hand: JSON adapters are generated at compile time (@JsonClass), not found by
# reflection. Keep line numbers so a crash report from Play Console can be read (Play de-obfuscates
# it with the mapping file uploaded alongside the bundle).
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
