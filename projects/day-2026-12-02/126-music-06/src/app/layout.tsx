import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "트로트 감상 공유",
  description: "트로트 명곡과 가수 이야기를 공유하고, 가수 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 감상 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
