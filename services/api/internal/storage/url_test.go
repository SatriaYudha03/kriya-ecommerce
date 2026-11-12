package storage

import "testing"

func TestPublicImageURL(t *testing.T) {
	tests := []struct {
		name        string
		supabaseURL string
		path        string
		want        string
	}{
		{
			name:        "empty path",
			supabaseURL: "https://example.supabase.co",
			path:        "",
			want:        "",
		},
		{
			name:        "relative bucket path",
			supabaseURL: "https://example.supabase.co",
			path:        "products/tamu-sofa-1.jpg",
			want:        "https://example.supabase.co/storage/v1/object/public/products/tamu-sofa-1.jpg",
		},
		{
			name:        "full http url",
			supabaseURL: "https://example.supabase.co",
			path:        "http://example.com/image.jpg",
			want:        "http://example.com/image.jpg",
		},
		{
			name:        "full https url",
			supabaseURL: "https://example.supabase.co",
			path:        "https://images.unsplash.com/photo-1",
			want:        "https://images.unsplash.com/photo-1",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := PublicImageURL(tt.supabaseURL, tt.path)
			if got != tt.want {
				t.Errorf("PublicImageURL(%q, %q) = %q, want %q", tt.supabaseURL, tt.path, got, tt.want)
			}
		})
	}
}
