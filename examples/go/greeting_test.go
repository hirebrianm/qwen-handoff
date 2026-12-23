package greeting

import "testing"

func TestGreeting(t *testing.T) {
	if got := Greet("Sam"); got != "Hello, Sam!" {
		t.Fatalf("unexpected greeting %q", got)
	}
}
