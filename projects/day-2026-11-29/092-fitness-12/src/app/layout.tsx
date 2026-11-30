import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "목 건강 스트레칭 페이지",
  description: "목 건강을 위한 스트레칭과 습관을 기록하고, 회원가입과 로그인으로 나만의 스트레칭 기록을 관리할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
