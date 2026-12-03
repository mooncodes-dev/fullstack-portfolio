import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "레게 음악 추천 사이트",
  description: "레게 음악 명곡을 추천하고, 앨범 사진을 파일로 업로드할 수 있다. 방문자가 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
