import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "언어 교환 포럼",
  description: "언어 교환 파트너 모집과 공부 팁을 나누고, 교재 사진을 파일로 업로드할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
