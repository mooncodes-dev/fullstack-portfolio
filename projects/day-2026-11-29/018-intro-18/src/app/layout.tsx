import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 추리 소설 독서 소개 페이지",
  description: "읽은 추리 소설과 범인 추리 노트를 소개하고, 회원가입과 로그인으로 나만의 독서 기록을 관리할 수 있다. 방문자가 소설에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
