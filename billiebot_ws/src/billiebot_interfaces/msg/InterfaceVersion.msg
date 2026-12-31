# V2 interface version (V2-IF-005; SW §11.6, §30.5). Single authoritative source.
#
# VERSION is the semantic version of the V2 definitions listed in interface_register.yaml.
# DEFINITIONS_SHA256 is the canonical digest of those definitions (comments and blank lines
# removed; InterfaceVersion.msg itself excluded); test/test_v2_interfaces.py recomputes it, so a
# definition change cannot merge without a deliberate version change recorded in the register.
# Legacy (pre-V2) definitions are not covered by the version.
#
# The constants identify the definitions compiled into this build. The fields carry a version
# observed elsewhere (for example in RuntimeIdentity, IF-ROS-26), so that hosts can compare.
string VERSION="5.0.0"
string DEFINITIONS_SHA256="6298ec2388d67cfc8f6c11c3badb2360a81a5c11879ddc4425c23c3056072954"

string version             # semantic version; compare with VERSION
string definitions_sha256  # digest; compare with DEFINITIONS_SHA256
