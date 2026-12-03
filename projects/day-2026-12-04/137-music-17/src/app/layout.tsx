import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "살사 음악 추천 플랫폼",
  description: "살사 음악과 댄스 곡을 추천하고, 음원 파일을 업로드할 수 있다. 방문자가 곡에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
