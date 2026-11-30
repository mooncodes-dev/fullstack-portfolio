import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "국악 감상 페이지",
  description: "좋아하는 국악 곡과 악기를 기록하고, 회원가입과 로그인으로 나만의 감상 목록을 관리할 수 있다. 방문자가 곡에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
