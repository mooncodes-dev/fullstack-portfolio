import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "발레 연습 기록 사이트",
  description: "발레 동작 연습과 공연 기록을 공유하고, 동작 사진을 파일로 업로드할 수 있다. 회원가입과 로그인으로 나만의 발레 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
