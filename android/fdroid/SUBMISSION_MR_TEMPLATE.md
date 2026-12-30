<!--TEMPLATE FOR NEW APP INCLUSION! For updates or other types of MRs replace the text below-->

## Abstract for new app inclusion

### Please introduce the functions and usage of your app in summary, and also attach some screenshots.

Rúa is a free and open-source Android client for community-maintained event agendas. Users configure the HTTPS URL of any compatible Rúa agenda and browse its activities without creating an account.

The app provides text search, municipality and category filters, locally stored music-style and favorite-artist interests, and an optional geographic center with an adjustable radius. It can share an activity or agenda, hand an event to the Android calendar using the system calendar intent, and schedule periodic local notifications for newly discovered activities. Preferences can be exported and imported as a JSON backup.

Location is optional and is requested only after the user explicitly selects the current-location feature. The app does not include advertising, analytics, Firebase, Google Play Services, or tracking SDKs. The configured agenda server will still receive ordinary network request metadata, such as the client's IP address.

**Screenshots to attach before submission (must be real captures from the final release build):**
- [ ] Main activity list.
- [ ] Main screen showing the expandable location and filters sections.
- [ ] Settings / agenda configuration.
- [ ] Interests and geographic-radius settings.
- [ ] Optional: event detail and Android share/calendar hand-off.

### Please elaborate why you wrote this app. Please highlight the unique functions it provides over other similar apps in F-Droid.

Rúa separates the Android client from the agenda infrastructure. A community, venue, or individual can operate a compatible agenda, while each user chooses which agenda the app reads. The client does not impose a city, event source, music genre, or personal profile.

Unlike a single-provider event app, Rúa can consume different compatible agendas, including self-hosted instances and static agendas. Personal interests, favorite artists, filters, and geographic preferences remain on the device instead of being uploaded as a user profile. This makes one client usable for different regions and types of events without a central Rúa account or a proprietary push service.

## Checklist

### Policy

**Please check if the app meets all the policies before opening the MR**

* [ ] The app complies with the [inclusion policy](https://f-droid.org/docs/Inclusion_Policy). **We require the app the be actively maintained for at least 6 month in public.** If the exceptions apply here, please declare that.
  * **Not met yet.** The previous proposal, [MR !62940](https://gitlab.com/fdroid/fdroiddata/-/merge_requests/62940), was closed because Rúa had not demonstrated six months of active public maintenance. Keep upstream development and releases public and retain dated evidence of meaningful maintenance. Do not claim an exception unless F-Droid maintainers confirm it applies.
* [x] The original app author has been notified (and does not oppose the inclusion). If you are not the author, please paste the link of the reply from the author.
  * The submission is prepared by the upstream author/maintainer, `tizzenn`.
* [ ] The upstream app source code repo contains the app metadata in a [Fastlane](https://gitlab.com/snippets/1895688) or [Triple-T](https://gitlab.com/snippets/1901490) folder structure. The summary and description must be included and images, icon, and changelog should also be provided for better user experience. The `en-US` locale must be included.
  * Re-check the actual `android/fastlane/metadata/android/en-US/` files before resubmission. The upstream documentation says Fastlane metadata exists, but real release screenshots are still outstanding.

### Docs

* [ ] Please read [the guide](https://gitlab.com/fdroid/fdroiddata/-/blob/master/CONTRIBUTING.md) first if this is your first contribution.
* [ ] Please make sure your metadata follows the best practice in [our templates](https://gitlab.com/fdroid/fdroiddata/tree/master/templates).
* [ ] Please read the [Build Metadata Reference](https://f-droid.org/docs/Build_Metadata_Reference/) and make sure your metadata is valid.
* [ ] Please read the [Quick Start Guide](https://f-droid.org/en/docs/Submitting_to_F-Droid_Quick_Start_Guide/).

### Merge Request Setup

* [ ] The title of this merge request should follow "New app: app name" format.
* [x] Please make sure your fdroiddata fork is public and your branch is not protected. See <https://docs.gitlab.com/user/project/repository/branches/protected/>.
  * The existing fork is public. Re-check branch protection when creating the eventual submission branch.
* [ ] Please read [our Git guide](https://gitlab.com/fdroid/wiki/-/wikis/Tips-for-fdroiddata-contributors/Git-Usage) if you don't know how to rebase your branch. Don't rebase your branch if there is no conflict.
* [ ] All related [fdroiddata](https://gitlab.com/fdroid/fdroiddata/issues) and [RFP issues](https://gitlab.com/fdroid/rfp/issues) have been referenced in this merge request.
  * Find or open the Rúa RFP issue and reference its number here. No RFP issue number has been verified yet.
* [x] Please only submit one app in one MR.

### Metadata

* [ ] Metadata must be put in `metadata/<applicationId>.yml`.
* [ ] Metadata must be a valid YAML file.
* [x] Metadata must use LF as line ending.
* [x] Don't add summary/description/changelog/images or anything that should be provided in upstream repo. Please check the Changes tab to make sure there is no other unrelated files added in the MR.
  * Keep Fastlane descriptions, screenshots, icon, and changelog in the upstream `tizzenn/rua` repository; the fdroiddata MR should contain only `metadata/es.rua.app.yml`.
* [ ] Releases are tagged and auto update is enabled unless there is a special reason.
  * No stable release tag exists yet. Define and test the tag/update-check policy before submission; do not invent a tag or enable automatic updates against an unverified version scheme.
* [ ] There is an issue tracker and contact info of the author so that we can report bugs and contact the author.
  * The public issue tracker is https://github.com/tizzenn/rua/issues. Confirm the preferred maintainer contact details before submission.
* [x] An AuthorName must be added. It doesn't need to be the real name.
  * Proposed metadata value: `AuthorName: tizzenn`.
* [x] External repos are added as git submodules instead of srclibs. You can update git submodules without opening an MR in this repo and the submodule is covered by our scanner.
  * No external source repository / srclib is currently specified in the proposed metadata.
* [ ] Enable [Reproducible Builds](https://f-droid.org/docs/Reproducible_Builds). We'll use your signature for improved security/reliability, also allowing users to switch between different channels. Do note that if you don't enable reproducible build then the apk will be signed with our key so you can't enable it later. If you can't enable this, please add the reasons here.
  * Investigate and implement the current F-Droid reproducible-build requirements for this Gradle project. Do not claim reproducibility until independently verified.
* [ ] Setup abi split if the APK is large and the splitted ones can be much smaller.
  * Check the final release APK size first; document why ABI splits are or are not useful.
* [ ] Only the latest versions should be kept in the metadata before it's merged. If you update the metadata, please replace the old versions with the new ones.
* [ ] Don't add any disabled versions in the metadata.
* [ ] The `commit` field should be the full hash. Please don't use tag or branch in commit.
* [ ] Choose exact categories from the [list](https://gitlab.com/fdroid/fdroiddata/-/blob/master/config/categories.yml). **Please avoid those wide categories if possible.**
  * Candidate to validate: `Schedule` (event schedules); use the exact category accepted by current fdroiddata metadata validation.

### Pipeline

**Please check the pipelines and the reports.**

* [ ] All pipelines should pass.
* [ ] All warnings and errors in the Reports tab should be fixed or explained.
* [ ] F-Droid CI runners are under GitLab's FOSS program, so there's no need for you to pay for any CI time. If Gitlab starts asking for phone numbers or credit cards don't submit anything, just leave a note in the MR so we know we need to trigger the CI.

---------------------

<!--Add the corresponding issue number or remove this if this merge request does not close an issue at rfp.-->
Closes rfp#<RFP issue number>

/label ~"New App"
